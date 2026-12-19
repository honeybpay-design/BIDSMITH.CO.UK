"""Stage 08 Stripe billing.

Stripe REST via httpx (no SDK dependency). Secret values are supplied by the
caller (fetched from Key Vault at startup in backend/app.py); this module never
logs them. Subscription state lives in bs_records kind='subscription',
owner-scoped like every other workspace record, so the existing RLS
self-policies apply: the webhook sets the bidsmith.actor GUC from
signature-verified metadata before writing. No migration is required.
"""
import hashlib, hmac, json, logging, os, re, time

import httpx
from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, insert, update

log = logging.getLogger('bidsmith.billing')
STRIPE_API = 'https://api.stripe.com/v1'

# Live prices set by the owner in the Bidsmith Stripe account
# (acct_1SomKZEh7wWCG5Nn). Amounts in pence, GBP. Override the allowlist with
# STRIPE_PRICE_ALLOWLIST (comma-separated price IDs) if prices ever rotate.
PLANS = [
    {'key': 'practice-free', 'name': 'Practice', 'monthly': ('price_1TYR9xEh7wWCG5Nn5cX8z4Tj', 0), 'annual': None},
    {'key': 'practice', 'name': 'Bidsmith Practice', 'monthly': ('price_1TYTNCEh7wWCG5NnDcoX3gFZ', 19900), 'annual': ('price_1Tn6xcEh7wWCG5Nn0UdZsZab', 143280)},
    {'key': 'studio', 'name': 'Bidsmith Studio', 'monthly': ('price_1TYTN7Eh7wWCG5NnLTsbDqkc', 49900), 'annual': ('price_1Tn71iEh7wWCG5NnqRu8EtWr', 359280)},
    # Firm annual owner price is GBP 10,728 (40% off). The existing Stripe
    # price is GBP 10,792.80, so annual checkout is disabled (annual=None)
    # until a GBP 10,728 price is created in the Bidsmith Stripe account and
    # its ID is put here and in Pricing.jsx. Never charge the old amount.
    {'key': 'firm', 'name': 'Bidsmith Firm', 'monthly': ('price_1TYTN0Eh7wWCG5NnHYJqXwI3', 149000), 'annual': None},
]
# Legacy price kept only so webhooks for any existing subscription on the
# old Firm annual price still map to the plan; it is not in the allowlist.
LEGACY_PRICE_PLAN = {'price_1Tn72tEh7wWCG5NnMUIsNqct': ('firm', 'Bidsmith Firm', 'annual', 1079280)}
PRICE_PLAN = dict(LEGACY_PRICE_PLAN)
for _p in PLANS:
    for _interval in ('monthly', 'annual'):
        if _p[_interval]:
            PRICE_PLAN[_p[_interval][0]] = (_p['key'], _p['name'], _interval, _p[_interval][1])


def price_allowlist():
    raw = os.getenv('STRIPE_PRICE_ALLOWLIST', '').strip()
    if raw:
        return {x.strip() for x in raw.split(',') if x.strip()}
    return {v[0] for p in PLANS for v in (p['monthly'], p['annual']) if v}


def plans_payload():
    allow = price_allowlist()
    out = []
    for p in PLANS:
        entry = {'key': p['key'], 'name': p['name']}
        for interval in ('monthly', 'annual'):
            v = p[interval]
            entry[interval] = {'price_id': v[0], 'amount_pence': v[1], 'currency': 'gbp'} if v and v[0] in allow else None
        out.append(entry)
    return out


def verify_webhook_signature(payload: bytes, header: str, secret: str, tolerance=300, now_ts=None):
    """Stripe-Signature: t=<unix>,v1=<hex hmac>. Returns True only on match."""
    if not secret or not header:
        return False
    parts = {}
    for item in header.split(','):
        if '=' in item:
            k, v = item.split('=', 1)
            parts.setdefault(k.strip(), []).append(v.strip())
    try:
        ts = int(parts['t'][0])
    except (KeyError, IndexError, ValueError):
        return False
    if abs((now_ts if now_ts is not None else time.time()) - ts) > tolerance:
        return False
    signed = str(ts).encode() + b'.' + payload
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, v) for v in parts.get('v1', []))


def _metadata(obj):
    md = obj.get('metadata') or {}
    if not md.get('owner'):
        for path in (('subscription_details',), ('parent', 'subscription_details')):
            node = obj
            for key in path:
                node = (node or {}).get(key) or {}
            md = node.get('metadata') or {}
            if md.get('owner'):
                break
    return md


def _price_of_subscription(obj):
    items = ((obj.get('items') or {}).get('data') or [])
    if items:
        price = items[0].get('price') or {}
        return price.get('id'), items[0].get('current_period_end') or obj.get('current_period_end')
    return None, obj.get('current_period_end')


def subscription_update(event):
    """Map a Stripe event to (owner, fields) or (None, {}) if not applicable."""
    obj = (event.get('data') or {}).get('object') or {}
    md = _metadata(obj)
    owner = md.get('owner') or ''
    if not re.fullmatch(r'[0-9a-f]{64}', owner):
        return None, {}
    fields = {'tenant_id': md.get('tenant_id') or None, 'last_event': event.get('type')}
    etype = event.get('type')
    if etype == 'checkout.session.completed':
        price_id = md.get('price_id')
        fields.update(customer_id=obj.get('customer'), subscription_id=obj.get('subscription'),
                      status='active' if obj.get('payment_status') in ('paid', 'no_payment_required') else 'incomplete')
    elif etype in ('customer.subscription.created', 'customer.subscription.updated', 'customer.subscription.deleted'):
        price_id, period_end = _price_of_subscription(obj)
        fields.update(customer_id=obj.get('customer'), subscription_id=obj.get('id'),
                      status='canceled' if etype.endswith('deleted') else obj.get('status'),
                      current_period_end=period_end,
                      cancel_at_period_end=bool(obj.get('cancel_at_period_end')))
    elif etype in ('invoice.paid', 'invoice.payment_failed'):
        price_id = None
        lines = ((obj.get('lines') or {}).get('data') or [])
        if lines:
            price_id = ((lines[0].get('pricing') or {}).get('price_details') or {}).get('price') \
                or (lines[0].get('price') or {}).get('id')
        fields.update(customer_id=obj.get('customer'),
                      subscription_id=obj.get('subscription') or ((obj.get('parent') or {}).get('subscription_details') or {}).get('subscription'),
                      status='active' if etype == 'invoice.paid' else 'past_due')
    else:
        return None, {}
    if price_id in PRICE_PLAN:
        key, name, interval, amount = PRICE_PLAN[price_id]
        fields.update(plan_key=key, plan_name=name, interval=interval, price_id=price_id, amount_pence=amount)
    elif price_id:
        fields.update(price_id=price_id)
    return owner, {k: v for k, v in fields.items() if v is not None}


class CheckoutIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    price_id: str = Field(min_length=1, max_length=100)


def install(app, ctx):
    """ctx: dict with tx, actor, records, put, save, get, audit_event, digest,
    now, fail, rate_limit, set_db_context, origin, secret_key, webhook_secret."""
    tx, actor, records = ctx['tx'], ctx['actor'], ctx['records']
    fail, digest, now = ctx['fail'], ctx['digest'], ctx['now']

    def stripe_post(path, data, idempotency=None):
        if not ctx['secret_key']():
            fail(503, 'Billing is not configured yet')
        headers = {'Authorization': 'Bearer ' + ctx['secret_key']()}
        if idempotency:
            headers['Idempotency-Key'] = idempotency
        try:
            res = httpx.post(STRIPE_API + path, data=data, headers=headers, timeout=20)
        except Exception:
            log.warning('stripe request failed path=%s', path)
            fail(502, 'Payment provider unavailable. Please try again.')
        if res.status_code >= 400:
            log.warning('stripe error path=%s status=%s', path, res.status_code)
            fail(502, 'Payment provider rejected the request. Please try again.')
        return res.json()

    def current_record(c, owner):
        row = c.execute(select(records.c.payload).where(
            records.c.owner == owner, records.c.kind == 'subscription',
            records.c.id == digest('subscription:' + owner))).scalar_one_or_none()
        return json.loads(row) if row else None

    @app.get('/v1/billing/subscription')
    def billing_subscription(req: Request):
        with tx() as c:
            owner = actor(req, c)
            record = current_record(c, owner)
        sub = record or {'plan_key': 'practice-free', 'plan_name': 'Practice', 'status': 'free',
                         'interval': 'monthly', 'amount_pence': 0}
        return {'subscription': sub, 'plans': plans_payload(),
                'billing_configured': bool(ctx['secret_key']()),
                'has_customer': bool(record and record.get('customer_id'))}

    @app.post('/v1/billing/checkout')
    def billing_checkout(req: Request, data: CheckoutIn):
        ctx['rate_limit'](req, 'billing-checkout', 10)
        if data.price_id not in price_allowlist():
            fail(422, 'Unknown plan price')
        with tx() as c:
            owner = actor(req, c)
            tenant_id = str(getattr(req.state, 'tenant_id', '') or '')
            try:
                profile = ctx['get'](c, owner, 'profile', owner)
            except Exception:
                profile = {}
        origin = ctx['origin']
        form = {
            'mode': 'subscription',
            'line_items[0][price]': data.price_id,
            'line_items[0][quantity]': '1',
            'success_url': origin + '/workspace?billing=success',
            'cancel_url': origin + '/workspace?billing=cancelled',
            'client_reference_id': tenant_id or owner,
            'allow_promotion_codes': 'true',
            'metadata[owner]': owner,
            'metadata[tenant_id]': tenant_id,
            'metadata[price_id]': data.price_id,
            'subscription_data[metadata][owner]': owner,
            'subscription_data[metadata][tenant_id]': tenant_id,
            'subscription_data[metadata][price_id]': data.price_id,
        }
        if profile.get('email'):
            form['customer_email'] = str(profile['email'])[:254]
        idem = 'checkout-' + digest(owner + data.price_id + str(int(time.time() // 60)))[:32]
        session = stripe_post('/checkout/sessions', form, idempotency=idem)
        if not session.get('url'):
            fail(502, 'Payment provider did not return a checkout link')
        log.info('billing checkout created plan=%s', PRICE_PLAN.get(data.price_id, ('custom',))[0])
        return {'url': session['url']}

    @app.post('/v1/billing/portal')
    def billing_portal(req: Request):
        ctx['rate_limit'](req, 'billing-portal', 10)
        with tx() as c:
            owner = actor(req, c)
            record = current_record(c, owner)
        if not record or not record.get('customer_id'):
            fail(409, 'No billing account yet. Choose a plan first.')
        session = stripe_post('/billing_portal/sessions', {
            'customer': record['customer_id'],
            'return_url': ctx['origin'] + '/workspace',
        })
        if not session.get('url'):
            fail(502, 'Payment provider did not return a portal link')
        return {'url': session['url']}

    @app.post('/v1/billing/webhook')
    async def billing_webhook(req: Request):
        ctx['rate_limit'](req, 'billing-webhook', 120)
        secret = ctx['webhook_secret']()
        if not secret:
            fail(503, 'Billing webhook is not configured yet')
        payload = await req.body()
        if not verify_webhook_signature(payload, req.headers.get('stripe-signature', ''), secret):
            log.warning('billing webhook signature rejected')
            fail(400, 'Invalid signature')
        try:
            event = json.loads(payload)
        except Exception:
            fail(400, 'Invalid payload')
        owner, fields = subscription_update(event)
        if owner is None:
            log.info('billing webhook ignored type=%s', event.get('type'))
            return {'received': True, 'ignored': True}
        event_record_id = digest('stripe-event:' + str(event.get('id') or ''))
        with tx() as c:
            # Signature-verified metadata identifies the workspace; setting the
            # actor GUC keeps the bs_records RLS self-policies satisfied.
            ctx['set_db_context'](c, 'bidsmith.actor', owner)
            seen = c.execute(select(records.c.id).where(
                records.c.owner == owner, records.c.kind == 'stripe_event',
                records.c.id == event_record_id)).scalar_one_or_none()
            if seen:
                return {'received': True, 'duplicate': True}
            ctx['put'](c, owner, 'stripe_event',
                       {'event_id': event.get('id'), 'type': event.get('type'), 'received_at': now()},
                       event_record_id)
            existing = current_record(c, owner) or {}
            merged = {**existing, **fields, 'updated_at': now()}
            if existing:
                ctx['save'](c, owner, 'subscription', digest('subscription:' + owner), {**merged, 'id': digest('subscription:' + owner)})
            else:
                ctx['put'](c, owner, 'subscription', merged, digest('subscription:' + owner))
            ctx['audit_event'](c, owner, 'billing.webhook', str(event.get('type'))[:64])
        log.info('billing webhook applied type=%s status=%s', event.get('type'), fields.get('status'))
        return {'received': True}
