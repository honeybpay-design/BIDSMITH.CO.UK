#!/usr/bin/env bash
# Stage 05 - synthetic document worker only; preserves existing preview and FTS.
set -Eeuo pipefail
umask 077
SID=73902854-4738-4fc7-9e64-cdd6f8cfb6e3
RG=rg-bidsmith-uk-prod
ACR=acrbidsmith93e18288
REG="$ACR.azurecr.io"
SEARCH=search-bidsmith-93e18288
REPO="$HOME/projects/bidsmith/bidsmith-foundation"
SELF=$(realpath "$0")
TMP=$(mktemp -d)
PHASE=source
JOB_CREATED=0
BOOT_CREATED=0
ROLE_ID=''
JOB="bidsmith-doc-lab-$(date -u +%H%M%S)-$$"
BOOT="id-bs-search-lab-$(date -u +%H%M%S)-$$"
A=(--subscription "$SID" -g "$RG")
export AZURE_CORE_ONLY_SHOW_ERRORS=true AZURE_EXTENSION_USE_DYNAMIC_INSTALL=yes_without_prompt
cleanup(){
  local rc=$?
  set +e
  if [[ "$JOB_CREATED" == 1 ]]; then
    az containerapp job delete "${A[@]}" -n "$JOB" --yes -o none || echo "CLEANUP_REQUIRED job=$JOB" >&2
  fi
  if [[ -n "$ROLE_ID" ]]; then
    az role assignment delete --subscription "$SID" --ids "$ROLE_ID" || echo "CLEANUP_REQUIRED role=$ROLE_ID" >&2
  fi
  if [[ "$BOOT_CREATED" == 1 ]]; then
    az identity delete "${A[@]}" -n "$BOOT" -o none || echo "CLEANUP_REQUIRED identity=$BOOT" >&2
  fi
  rm -rf "$TMP"
  return "$rc"
}
trap cleanup EXIT
stop(){ echo "STAGE05_STOP phase=$PHASE: $*" >&2; exit 1; }
step(){ PHASE="$1"; echo ">>> $PHASE"; }
trap 'rc=$?; echo "STAGE05_ERROR phase=$PHASE line=$LINENO exit=$rc" >&2; exit "$rc"' ERR
mkdir "$TMP/src"
python3 - "$TMP/src" <<'PY'
import sys,io,zipfile,base64,pathlib
root=pathlib.Path(sys.argv[1]); payload='UEsDBBQAAAAIABgHjV32g296SgEAABYCAAAKAAAARG9ja2VyZmlsZXWQ20vDMBjF3/tXfPRhD2ra9LpMGAhT3+ZGRVBERpbLGmiTkqZK/evNNi8M5ktuh3N+J999tVoCZXareN8qV88ykZCUkIh+DlYwGykT/2hImkFz6pTRN31N06K8ThjGmMzozC+yKCiZCixFss0LOi0x3k4JJ1ImnImyzHBaZlme44KUaS5zmpJZ8PR4V4E1xgXV0wPQzqGdcDB0HiNgMvl9Ubp3tGkAjYCQNuj7jnxH07ZC8x6k0Y4ZLdXucOxRo7bCHuruk2wLyEqI36mNvRL7ZL/3ro8vDuxOdX+UPYJRVgvElYVu7LhUQ5vO50VEIgxr1TTmYz5P0iiLcLBYrV+AGzb4Im7jg0SjtIi6EZzo3eas4vld7Gk7gYv4UIDVreGAKqCX9vlEP04p8aNOjlVHV/tPnUT8SwoWy1t4DY+e8Co8cZ0zhG/BF1BLAwQUAAAACAAYB41dyxBFymcWAAAVPAAAFAAAAGRvY3VtZW50X3BpcGVsaW5lLnB5rTtrc9u2lt/9K3Dd6YCMKephu03l8Pbaspz6NrG9kpq2o2g4FAlZrCmSJSlbikcz+x92f+H+kj3nAHxJcpJu15PIIggcnPcL8OHh4TBz7gVrnTI/jQInEx5L12E2F5nvMi9ylwsRZswPM3GfOJkfhSa7iZi7TLNoIRJ4cS9SHGYwLVnHEcw0DwZOmsHLRLhRmGbJ0qUZfsoc5jqh53uwD+tdDgwWRhkOiiTzZz7u7YR+5n8SiXlweHh44C/iKMnY3EnngT81mB8Z7I80Cg22cLK5waLUgF0MlvkL+Fwufe9glkQLhhvgGFMA8mc581MUCjkP8MvEKgPY+Uw3iFIgSr5eJgG8MmMnSQtQMJbGgZ8dHLw//82++H3UH1qvX7VbnRP6oNG787c4Kr9f/9Z/N7Q6r+1Wq4X/D65vLvu/WXzqe+nCz+aNFCXQOm0EzrTx2OYHw/75oPeT/aE/GF7f3li80+qcNlo/NFrw7sATM5bOHQ0ocvQuEJ8tkzBnkAlvOqffyZfmXKw8H8Wj6bQsFMLTgGLPR3EYC5GmsLHePWDw489IFsVrAO34QPVgGSLL+kkSJVq+RKIx81ewudACPxSpAgNCuwE1eRQVLbq7vCJGO34InAVxT0Xo34csikXIHNINg82iHX3JAPXURDVAyDAunEVqjSf0iPNxY9BA+p3K/fEHJWrhmJmIOHBcofGPH7kBH/BLLwc1GtOqQzoN6VwvgKltTScGbD1N4xcj1rxqs84xG83Y6Sn7vtNiI49p/Aj3PeI6G/3B+iOAKkI38gCok7q+z3UJM5r+IdwMyJjyN29Yc7SOBWv2QF5BdM+ad8DdlHVYiw1Y8xZ2PJesGB/LoSs/m7B//pMbBX70o1VgSRDNXgSCY/wI8NcCESoh6UecNX8GxWNjDl+5+QcYrDbjz8dHnVf+BjfhxFof+Zo4YN3V1bCcti9o03NhhJmFIMq5hZB8Q7IQAYoQ3Am4EaEptuql1BRjckbPtkjCzwRdkWLOe+H5zkW0YuMWDJz+cMpen3QmrDkQabRMXGABrr8CxOSXNntGLIlEIAH/AY/A+sMsZc8nBflIXkGd/nns3onwPpuzZ6RaEqRvYP3HUD58DEtIR3LoaMo/hgBAPvGaSuSwq4pB+DeHy2lGjzjYZs0LJxXyzU8ieEQbc0gqBG26nFnTdSacJHHWAOxbML9G2zwBbPQzFs1mqUD1a00qEgIM6uJRKBntqoDk0hxNJBr20vUz+DRB9SVfnomNsL5GPTznpMtXEtdVImZWDqgOB199DFuSuWprfQMjxQ/77vT0+JTNWHWnUu9gDdKklo7b3Um3jii86bbaLQ/wJXDhHkC1FRl4xEAkH0OUzxCC1BZyoHwRuNC2UiNUAyfJJCHP+AvQ//bb/u3V7j7KjaPcUmKG9LAVh6gcvvTVMhLF69ib+ctFhzkpk18l9Ri67q7f5fOuF2A/9IYigA/xDTALwd8hTIM21RnEZdZ6gwTRTm+sIrzRKxw0iaD0CYJWrlhcNxhHB5+CR3cwHDRT5EwiUIGEpwTtIwrou88gcMcxhAH8HvsrEaRWi6ZA9lDqGm6hSDLvvNmlykMkakguZCbdmg8k0tpvSJvgpcKfArHByYG45BG3EMt/9vg8hKLXNylQU1kCzhn7E8Iohj12Z9MKY27hW/NeZDZyRwNDTF0nEFb7u1bz+87eVUSQEwQaZjqmn84geoJlrnJJrd5Y7ZOTFmG+Qsw12EfXFbEexOwwhdCRvkRx/iOFcGTRNq7wA+3pFSGnvyqH5mroZUwlGMV1SnkMPoogrMH+oScSyO3klC/hM/UzUBHJMLlUk7yiT8NLnCfbCSFXSa0rJ0hfwAm1CbTu3pLgzCyyY6BDN8GgHiHb1Pjg7QXHx3it7QcBDAf2AxgFAmUuXpgr9Tt3jbDv/mlK9/N5z1zGKhuJ5V3/qG1woBeyJ6869OR72dyOV/C4uDfpyeBz4d/Ps2JUPm70ugX5kXmB1n19q5GORsssXmZ1LZWoQzwwU+cRPD9NMUCrQPoWmjY38IUNvLBGyVIYEnlbmbRaDu7VSCD0BkvMV1CvzZbx59KBRHlt/dCqs0PRaMm90CwenWBZ5S2pFBmhnFp1Rwa/lIOUWGZRxAInAWbpX/YeChiywp0L92GPC8FN6Z1ukS9RItPLXVEybOGnwB93/mU3IoF9yZHQrK9wJdU1hU/BxBMfIJrgcnzcv7ygElN9nFYstyXCOrj4xI81vc7kZShWMRltsM5T+ZSFMtHH5XxLdFTWhWuNHJNie8VTTXklueUGPP7beXSGLmyd0WN/MRWeJ7wrCLgpjZy7SXQFSikfyP45ertfCtSolAB8KBpRzIRoVEFMxViFjfHMo8S/Rxu3ZdXEu0VdVZph7ZVSH4Mjs23QDN5V6mHwhcjmkce7XOpdI6ESuFEvaRpgF17sY5UHQJLIk8M2AEkiAM275NI2Mowr/1MQQMq1uEcOSqsjy8/dEiUMhJh49D2B4R0MchlkxgJq6hnUUkYK3i6v92KyXjkDtQDKFNhu/UkMaIgbzxtdjtNMbowneplDoGLTeGElcotxyZoJ8Om2N5DmImPvltEgbxKvVtHFBtUJn0AFCbyxF3C3rmxxiefNEhQn4YDVYlx3pZMKNkpo+4yYakeOCRpVRsGYu7JIgMKHSk5ET21IhQ4xBqvnSloVyPf5Sh0rIL0wrTryuCFFdGQjPoCrAy1ptQzeX8TZmmEqCxEL8waP5STU1Jq4WMYU35PqqpG4j0AlqQgEhlSjzUQviziQFM2FdfhL6jfo9taKetHJye67+GmoecO5gxaRS2zbviaFWW1N3DK2yaaWFCsCpYL7kBCs7BTc5cLRlCLIXoQIwO04C2FAqWTxvrcwh8Dv8J4br149PJWtEs+HZBonWvlsYcGHnFXd95njBN6ldo3BaYeUd8dyK2Sz8SDWMibO/ACs3ZlCmoLPuqEmSba++Jr4ahCy12F23Nkzs7R+uYS4bqRQ3rnzPfsVcnhxz4oIvrzbI3jWKAEUe1EQCHJWGrEWGAvp4A4ikAMA08UjDZAvq+4hB1KoSarvHVdUn8vM1Tpufd8xJApD2ucuiQCcsPg0bSjU9Ipa8upc3n3mTnAPSpjNFyi3XJ64eB6mT0DVA6gTDKgn/HXnJDAJEE5x/QKpcWGGixFX8M1mywhqBhFL7Lb3KnhYYFPBYTPZbPJaT3IusP9cimQtrVdRrxSdHEYizNkyCMhxaQnHpuHYacxajR8mz8edDVdeHrutGIVvohAM+joEwH61tSs1c0vhU8U5Dq5smaAv46j4KEDenR3SGib+ZPyZvm74oaF4fkWT3oM7wRCYCPm81adSc/8D6PMVm5QECh6pL135u7S6csYD7x5viwEQR+1ExD1Jv4GmZZBzKmzCqKo+z6IYIR0cuIGTpuz8E2QLpT+xbSy3bFsDyLNKwMkb0lkWr0pjwYLbQQAmRt4Mct584nuIqvfCu1bDPaiD8JsTlA1G2MBEeBYBNXuBj7kqNl0hP7a+a0EuHgTRkw1L/YR6h1t1D0F4ipIHkVgv7qe5BNf2Ie1OwfM/+kkUjvmvt4Of7d676/7NiE+2QE4jSLKyBIqxvwr14vZ29CLUIJpaHGlNu81mmuVt8B+ORft15/VrmgB1GTDzCZQjekrNUGRNXofi+SUMz28UvfQCihvd40nCo0hF8ui7WJyRgNxosQ1Lan0FJ3reA1O++BxaTgUtZx9a2PN2/AoucqD52FagpCsAF5BmpHuGTCyNZRIozX5llIKRLnMuHFDt1CJbd1BZoLiCHB5DGpRG1S6rW4jOqssYU5jyAep0UdWrYv3ceubnS8Ao8T/RcRDY3AWwRSSMH5XAZV0RPWBjlNyRSQ+AkaaQxbwGUsxNmcdYhSWYOQMqtOc0zkuqSqOUZxdap9V6YyXYpcqWqY25zZvjVgt3qg1iCqe4tFWWfcNuBORaDHvxJTF0xkQIMZXSIUhMxaiEqkHYc2gy48+Sjg17zg+PNPiim/MozTBObNhPo9Ede65huTnLd0XrgneKA5RbHq4ai7Sh3jd879Bgh8vwIYyewkN9s1v0JIVuLeMgcjypWjGeoVEPUNFlYzZU4YmSSS4OfvfLCEO+suIjWl8x5SjBirTUbRM2dKiYyKX3XHfbRAUlt6RInVbnuNFuN1rH4J/pHW7TQKRQzYLIfYCPKaUjhG9jRK+q2EOsmzXQEBrvKbXv8ld8k9NnUXVXYY7jbVH4tv93KfwMUZut3B+zdMTBVOhB2VIpQZFUOtgjPKeO+7CvYCliN6LKuxLhPQVtgVBdkWrYgiJBscIhHbvfmUeDylzpDNJ1QjuaonclP1Bq1G60XC0CE7IbIcx+ILATM4Lv2Knoj4qp37B3kMlEYQAVTwnVAEahQS5TKH6yiDnS9aTYYHYCpcypyUbOfQpl3ZpNobqLPDpLLg0TCze77Mp8t2X121q+RweO+I8g7tgCJqT8/1EhSm990jo2Tloner2fBJ6t5hT+YYGP6yqZ82XoPDp+gMkzr1MEjtzqj0xMTFKqgrSkULLaTCTIes7MGcQ09GYa/1msud6tjnzA5hzXiY0ZsRHA03tsT3Oz2RyVupH/UEeP+CX1570TgNcWpDd0DIxfmOw/8B2iafVuD4usht6ZyLZE08nxY0uJLyDBdf1oifJZqM08yORlqxn7WTPqJsOeqJSgT2rWGUsxF9zt2Co20351poFvN9NAiFhrt3ZMkWMdjoVnYSuRm0jzqJzh4A+FxjJh+FzKUujVy775dpirrecf8fzqBt7cCAL/HhtCzXwQ8/QgbUKePl1Cot4InDXkml3VAfrRwRaV1FfQt84JautxS1UWFcWue2HuxBDaXLLbZuzNXnS74MdpkrXlYm5jIa+YNN6pGSBKrp/FVhE286VbjjQ2qSMgLMVMTh2VGDM0WGGV6xV7dPVGTUMLr55t8eZe7vF6u/HymsWQmTOQNl17qWjQtsNpbXmcigId62fKCvZ5oZxeVdSZePdF23URlS6edBbYAePp0nWBO9hWLFopOHG36b0PgLSqZEnWCoIAQxsii5Q15TeDriscYqRAKVSeMzwprZ7w7MmLXoCBPEX/oAogBQPNSGBTWBoSNco+k6eUtuCALdBCNMmq7/4qazOQ4aDpCzQYLNvzhL4ACRD9MF6qTthmR0SPVjLmqP98Mm5NxiUufHJWtFIfQVzY7CB9RKdaaSauDA2Uy5hBpMt0efi3cyJYdNYf9bLWL3fSz3JXVvASeK0uYiA7535WLRLyBrI1fn7ozscPsvX5IDUC+15540q2/jf0eo6vEdCkgBND+IkzS+PDou1QuUhG93sYRnyI3xDOs2JfOuDFtFR596J/DpGe77hpfh6mEAsY7MBI/nR76de5Q0tlG4M5C+pA+ykl1VBHez/uAzWQfKI05N/D2xt54PIg1qmCYN9PY6YRFSLRjQJlyNGZJkMtjFKXuZi1F+lfwBxoG0Cb0hnq/oBbUe3OLtRTqEqmt1zEqZbvU8kPvqD0YNMxcExUdb5WeW4reT0139F4WQiW6i6Fi7F2ZcuDPFnwpbzbpvY1JkciP9HYsQvpd3Z8FmZZgUAnY1S0xpESlhfU8gnbTXvVsnfHUi2l0tJxgtpGYlk07BdylKoL3FpdbpP3n1BT8xl5Hz9f6G4tzKmvn4NJnC2SIWWp1N3PDwG2GCEnq3OYQtEQ+qm67EKeoTJLngJYVlu9WWs1+c3HaKgTy6quqSgrl55kLs9VcKIExNV+nKw5Z2V5QY5RSC6fDXquOwDwQW+Ve8lxVgGBErJkAX4rRbG6fiY9ATksGfF30ikJoAwCaNJAAZ4DbDfnIMxblY7OEadZIm3yI2riQxZfTW34Uf2m5dlWPqbaPZ9Lwr5hgygQ6OiAjY70PFMQn0eGnCXrvIChomQNxDCxQuLDe3mU8WKR0u58TZVSdoXKnpA8pP+rdQXM607BCz98TaarjHcbAJgssazSSEqQPWi3awH+fTYTdEZbkXKeTln1k52DlzC1YKOTOmf29Che5EuZvO5rE5AjzDHS/+/sr3gBN1s6gfW8GssTgUl3VUbrRDnFcd7mnmxq6kAX2HJ0ykl7bi3McvDU26I9i1xCPo6LKRNyBni/4VHGdeMRV81MSCYWKZ0G9nMdhdpS6imTgmGgxTPg3xnJFM8lnxI/A+9YSdNwROUVKpb9JRPF3Dtt0vBnrfULcRBF8xWWnCd4VOTRicS/8smuam/KJgMeI642FdlJ0iYvRDbM6iDxk2An6pQ8Z0chGtAKFfsmFcjlssKgiov4xNx6el05PFJs33N09Fd4L19/JfOlk/7bEvjs6Zde2IlijDoxW4Za9WSsPIGQ4e7i+nL4/nr0kz0cnb/tt07t4e83o5/6o+sehe3f+0MIXreYg5XHYsAPl64wsRgDVVYmGo5FR0Ty7h7FCTx640f4RwcmfpxodOX+DKKBmPkri6t7/cBedRKvWvyJ82Tld+fHlSwHUq1uJWV9e3HHVDQ2a9kQzfPAkdH9907ruNVotRvtUzM/a/mGnUNdKs+95J3SIt/3KANP6GbJmYpN2F4s/6KDjjCxwe1A9RhjDg3JDcMSOTWVvskLNPn5vVW9pQq0SRzyt+Yyxj++wLtutSsGBct5lxwzd7EEEJ7tQG6Z/7mGGUZPWv4XG+Yyc3UoeyJ5N03TVTv1z6UDDAN3BUHEMVV/m5ejwH8pkaPiRoKJ7QkDcDV2mhZ17PFugmwbVXudkC455k4DtILHWHZjlThiqApAHS/7V30ws4H97vzCvr0Y9gcfzkdgS9z40m5Q/C3TeSWy7Lljga1KwitnQP4m/bv0y7sZO/DViwr0ih4IT26R68oL2yjO9C4lUwb93u3NcDT4pYd8se/Oh0N1TwlvRmzxQDVNHBO7a/nVrLPiUtHX3IQqXUct7VUgqFz/uvwXi+7cbGcQOLBRj1f05MkwVYNtXt2uNNraju2v2PF//vO/YKRRH/pvOYRdTuUWXkCjk3uzQo45j6pq4srMRPpmVYEqFqr8m/6mRR1EF/eI6mImCDU53/YGdCPb7n+4vuzf9PpfELFj1rL98m5/UmFaF+OlvByA6imbREnOx9xFQEwpXvIv9wYKLslkJg/cBQLVRP20EmKx/IF9ynBMzo62r6W0OG8r3a71BEtVgcQy0KiqqmUN5EuhapNXMorcQZVfKmuQwRk73UoPsLBNojRtqJscSvRV1aRbm9tV4WpcuVkEo5+545XPr9y1qC3Yvuu1W3Wu/lLVWSW7n7dmi0YSZqlFa6VKJl1QLeX0QixXkjN4r8I1eR+mnoOV9BU8nVD3rJZiJ3mKjSrw8A8r19vNjlJPtqAWNEDpniLolazv6yyYnJUryGRgJmV2W9CK2GvL4poMp+gIEjOrZlukTfbg/K19fjP8FYJY73p0Xnjpfab7Gf9S5AY7TqZw0H/HzXzo90a3A4gmo8F1/8P5O0D50h72bu/69tX1u1F/8ALOObnb2aJ9edv75X3/ZgTrIJskn6VSQJnZvQTp5haWDG4vVTw77/X6d6Nz8Hvd/OwJNBWzeifDXqg68Zw7CTAMtJj+QBZqKwdnVO9cNHuX7w10aktB5iNZXeutQvkWBIU/q9N64OP9JiwGbRvyYNteOH5o27wrM+qD/wVQSwMEFAAAAAgA+QaNXT/OuVtaAgAAhwQAABkAAAB0ZXN0X2RvY3VtZW50X3BpcGVsaW5lLnB5fVRdb9owFH3nV3i83NClXaBi0yLlgTJUVaqgAtaXKLJMfGktJY7rOB2s4r/PdmiBrqqfru7HuR/nJKJUlTaEV3lTojRUCYWFkEhYTVSnw3FNdCODXtwh9mn2J1EXa7ExjcYghcVWmkc0IicrwWMiZN1oJnMk11d3ZBj5dwHh+zyOjPsmg+gyOo/65/3hBWQ934LVNdqBVvBtplCOciMqCRbZ9fYJHLV4Rh6WdhKNeSVro5vcBDb+GYKsjEPZVxMmOSlTqLR4EJIVtH5kg+F3yBKLam2P9pq0r/kvZ+8/6VqgDGyJYg9IS6bsVkkyeAU6eNN+lkJdNTpH6rwOdOBx1pUmnBnmhg1WIOQzKwSH8PjsBmsD2dnP3p4W94zexqcHcSi9tzhuclSGBPNGGlHiROtKh/esaFqzFyu7wSG7qDHWTNRIRn4xe0OfF8BNO5GdTzWGsNzBIoe2U51XChMo2OocvgKDs8t2K21P5rfHZ8HRKiR4AWbvvv2Lc6ybwkD84s9TQ5y21rQpV6gh7ofgtNIG7HbGyhRieNMa7LJdeFoy+LjkVXauItvtwjL0457wp9Moa4lylPQ9c62vZWvxyFzgI+kc5VrCsi+J9iw7+7iDI8logfaK9KlBvQ38FKEtPLuMfgx6KaxFYewets+664MEnwi8eHMH3c4x36dQ3Q0QKyArAOyG6f6T2lN/zPyB7U+YvmK8JfQ9y0oLaQJYLEfXk2hIb2fj0S2dT8az6WI5/z1e3symdHJ/82syHU/o3WixsHViTSiVrERKkwSo/QyEpBRi/3fp/ANQSwMEFAAAAAgAOAeNXUejHI5IBAAA7wcAAAkAAABSRUFETUUubWRlVctuG0cQvOsrGsghCUBRRgDlEJ5oUraIwJIg0oec5OFs7+5EszPrefDhkz8iX5gvSfXskqYdQBBIzk53dXVV7U+0TqphenNL/379h0z0ViWuKB5dajkZTZXXuWOXqFepvbratCbS3odXDnianE+kHOXeelXR/Gk1pVWihh0H1ImU9h4XG3wyLnFwytojLlSktOY+SQHSOSbfoV5tLE8osVNot1pOyIfStdQMrL2LKWSNW4qCiqh37R3qPS3fTcp5qCKt7+fXv93+XppIZ+pU3xvXxAmhTQASH0xjgOSm4mB2Kpkd3/DOVOw0Ayb15Vemt9ZvCU2TMhgH9zXQR1qeCFlhImtNU+5ZdfQ5TYi7LQPF4+J56J74gF914EKHoooro3+geP4lB6b5itasgm6BoeKDTJSC4R2u7U1qKWrfM8AxaMLokzJhjjjecAiKEpgOvsoAoy6KKxf34LaUkPa42hlnIs7KMnTL+hVwtEmgwrspvcfcygJFzaHM1qkjea1zIIwYQRShNn388w8q9F9oRSUlqoigZ0qblodRCtJvT525VpgaQwq9FdVYdsAR72fQXBHWcBnU2aFyCzzTq6sl14yTQFAu+W3ksCvIz3okqCQWijW0qRKYP80mmGpzSEK4AL2gCRQoWb7XjKumLkOWCtIHD/foCiHNwIfdD9h7H6TP9khnUBBZH4kPrPPQ8qkspQAsxWNEEeqAEAU+ZxMGlqQ6aAOfO8iyNrISy+heIEAGDrpP8jMWLdD4oHSirYgUN6LUlyFaFdsJ1cpY3PeRq7NQaKesqYr2zj5fLJ8HabQeirB8LR4sF2osyZp0HJ2qZGG/wGk3j3Vt8DkdexE0/nqMtePq15N1r4tS4T5RWhRg8E6Vg9qi9GL5oZT/nDkz/Y31FaFjOjw3QFW5MqkYL3gbp/RcrH4ZADJrVFpoAp/kiodHq1njXlETcuriIDxkC+1MzCIjUZudEepXnge5FPSQLPRdxm2gR+wG5oCDA9QFphFvJgHKunhwMCCJrGIRsZQZY0vl1CJgvgyKLI9M6cFTNI3L/YT6vLXiAVf1HpFYMu7dZi1MwIrKISoHlQ4Z+/O3uLrk89yVLUtWVTPxPAOvBFfiDsJU4UhitCRTQb5NAD6sZQyZNWwje1wIz2abkY0kiCXfx0fi+IiwGLiTJZOqy+ht2R3MeH59IFmzBR9F2Fsc56oRWwffjQEnI1rfxBl9Wm/m7+/e3L6s/3rY3N9tVouX5ePi44e7h83L03xzj3/r9afvDSrvD4xQaJXYmZ7eXIj6ColbZyxsDn2omyEPPUZg+T4oq80dfDQkzOB23/XWiK6n9JahFx7zc3geYnOs0/n9B02ZrsupqHg0nIhc1OOkCrL/gG7j9TG8sbbSawzXeDLvqJaTG9ihvzCtk8h0PB1cWkLk4eI1WbJQMrnxUu5/cZ2xcovDnbxvS84Whyo7vfoPUEsBAhQDFAAAAAgAGAeNXfaDb3pKAQAAFgIAAAoAAAAAAAAAAAAAAKSBAAAAAERvY2tlcmZpbGVQSwECFAMUAAAACAAYB41dyxBFymcWAAAVPAAAFAAAAAAAAAAAAAAApIFyAQAAZG9jdW1lbnRfcGlwZWxpbmUucHlQSwECFAMUAAAACAD5Bo1dP865W1oCAACHBAAAGQAAAAAAAAAAAAAApIELGAAAdGVzdF9kb2N1bWVudF9waXBlbGluZS5weVBLAQIUAxQAAAAIADgHjV1HoxyOSAQAAO8HAAAJAAAAAAAAAAAAAACkgZwaAABSRUFETUUubWRQSwUGAAAAAAQABAD4AAAACx8AAAAA'
with zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))) as z:
    expected={'Dockerfile','document_pipeline.py','test_document_pipeline.py','README.md'}
    if set(z.namelist())!=expected:raise SystemExit('Invalid embedded source archive')
    for name in sorted(expected):
        data=z.read(name);(root/name).write_bytes(data);(root/name).chmod(0o644)
        if name.endswith('.py'):compile(data,name,'exec')
print('STAGE05_SOURCE_PAYLOAD_PASS')
PY
if [[ ${1:-} == --local-test ]]; then
  python3 "$TMP/src/test_document_pipeline.py"
  exit 0
fi
LOG="$HOME/bidsmith-stage05-$(date -u +%Y%m%d-%H%M%S)-$$.log"
exec > >(tee -a "$LOG") 2>&1
step project-guard
[[ $(az account show --subscription "$SID" --query state -o tsv) == Enabled ]] || stop 'Bidsmith subscription not Enabled'
[[ -d "$REPO/.git" ]] || stop 'Restore existing BidSmith Git checkout first'
cd "$REPO"
case $(git remote get-url origin) in https://github.com/honeybpay-design/BIDSMITH.CO.UK.git|https://github.com/honeybpay-design/BIDSMITH.CO.UK|git@github.com:honeybpay-design/BIDSMITH.CO.UK.git) ;; *) stop 'Unexpected Git remote';; esac
[[ $(git branch --show-current) == main ]] || stop 'Expected existing main branch'
git merge-base --is-ancestor 29c9304 HEAD || stop 'Stage 04 catalog source not present in this checkout'
ENV_ID=$(az containerapp env show "${A[@]}" -n cae-bidsmith-prod --query id -o tsv)
WORK_ID=$(az identity show "${A[@]}" -n id-bidsmith-worker --query id -o tsv)
WORK_CLIENT=$(az identity show "${A[@]}" -n id-bidsmith-worker --query clientId -o tsv)
SEARCH_ID="/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.Search/searchServices/$SEARCH"
[[ -n "$ENV_ID" && -n "$WORK_ID" && -n "$WORK_CLIENT" ]] || stop 'Required managed identity/environment not found'
for id in "$SEARCH_ID" "/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.Storage/storageAccounts/stbidsmith93e18288" "/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.CognitiveServices/accounts/di-bidsmith-93e18288"; do
  PNA=$(az resource show --subscription "$SID" --ids "$id" --query properties.publicNetworkAccess -o tsv)
  [[ ${PNA,,} == disabled ]] || stop "Expected private access on ${id##*/}; found $PNA. No networking changed."
done
step approval
printf '%s\n' 'Synthetic Stage 05 only: build a dedicated document-worker image using the accepted Stage 04 image as base; one temporary manual job, two-page OCR, three embedding calls and one Terra response; private Blob and dedicated synthetic Search index.' 'A temporary identity gets Search Service Contributor on the existing Search service; role and identity are removed during cleanup. Worker/API permissions are unchanged.' 'No real documents, no FTS changes, no DNS, no customer access, no database migration. Synthetic evidence and lab index retained for review. ACR, Job, OCR, embedding, AI and storage usage may incur charges. Global inference may process synthetic data outside UK.'
read -r -p 'Type APPLY-STAGE05 to proceed: ' ACK
[[ "$ACK" == APPLY-STAGE05 ]] || exit 0
step save-source
mkdir -p deploy/stage05
for file in Dockerfile document_pipeline.py test_document_pipeline.py README.md; do
  target="deploy/stage05/$file"
  if [[ -e "$target" ]]; then cmp -s "$TMP/src/$file" "$target" || stop "Existing source differs: $target; not overwritten"; else install -m 644 "$TMP/src/$file" "$target"; fi
done
if [[ "$SELF" != "$REPO/deploy/bidsmith-stage05-documents.sh" ]]; then
  if [[ -e deploy/bidsmith-stage05-documents.sh ]]; then cmp -s "$SELF" deploy/bidsmith-stage05-documents.sh || stop 'Existing Stage 05 launcher differs'; else install -m 755 "$SELF" deploy/bidsmith-stage05-documents.sh; fi
fi
step document-worker-build
HASH=$(python3 - "$TMP/src" <<'PY'
import hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]);h=hashlib.sha256()
for f in sorted(p.iterdir()):h.update(f.name.encode());h.update(f.read_bytes())
print(h.hexdigest()[:16])
PY
)
TAG="stage05-$HASH"
DIGEST=$(az acr repository show --subscription "$SID" -n "$ACR" --image "bidsmith-documents:$TAG" --query digest -o tsv 2>/dev/null || true)
if [[ ! "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]; then
  (cd "$TMP/src" && az acr build --subscription "$SID" -g "$RG" -r "$ACR" -t "bidsmith-documents:$TAG" -f Dockerfile .)
  DIGEST=$(az acr repository show --subscription "$SID" -n "$ACR" --image "bidsmith-documents:$TAG" --query digest -o tsv)
fi
[[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] || stop 'Could not confirm image digest'
IMAGE="$REG/bidsmith-documents@$DIGEST"
echo "STAGE05_IMAGE=$IMAGE"
step search-bootstrap
BOOT_CREATED=1
az identity create "${A[@]}" -n "$BOOT" -l uksouth -o json > "$TMP/bootstrap.json"
readarray -t B < <(python3 - "$TMP/bootstrap.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]));print(p['id']);print(p['principalId']);print(p['clientId'])
PY
)
[[ ${#B[@]} == 3 && -n ${B[1]} && -n ${B[2]} ]] || stop 'Incomplete temporary identity'
BOOT_ID=${B[0]}; BOOT_PID=${B[1]}; BOOT_CLIENT=${B[2]}
ROLE_ID=$(az role assignment create --subscription "$SID" --assignee-object-id "$BOOT_PID" --assignee-principal-type ServicePrincipal --role 'Search Service Contributor' --scope "$SEARCH_ID" --query id -o tsv)
[[ -n "$ROLE_ID" ]] || stop 'Search bootstrap role not confirmed'
step document-integration-job
python3 - "$TMP" "$ENV_ID" "$WORK_ID" "$WORK_CLIENT" "$BOOT_ID" "$BOOT_CLIENT" "$IMAGE" "$REG" <<'PY'
import json,sys,pathlib
p,env,worker,wclient,boot,bclient,image,reg=sys.argv[1:]; p=pathlib.Path(p)
body={'location':'uksouth','tags':{'Project':'BidSmith','Purpose':'Stage05SyntheticDocuments'},'identity':{'type':'UserAssigned','userAssignedIdentities':{worker:{},boot:{}}},'properties':{'environmentId':env,'configuration':{'triggerType':'Manual','replicaTimeout':900,'replicaRetryLimit':0,'manualTriggerConfig':{'parallelism':1,'replicaCompletionCount':1},'registries':[{'server':reg,'identity':worker}]},'template':{'containers':[{'name':'documents','image':image,'command':['python','/app/stage05/document_pipeline.py'],'env':[{'name':k,'value':v} for k,v in {'WORK_CLIENT':wclient,'BOOT_CLIENT':bclient,'BIDSMITH_STAGE05_SYNTHETIC':'YES','PYTHONUNBUFFERED':'1'}.items()],'resources':{'cpu':0.5,'memory':'1Gi'}}]}}}
(p/'job.json').write_text(json.dumps(body))
PY
JOB_CREATED=1
az rest --subscription "$SID" --method put --url "https://management.azure.com/subscriptions/$SID/resourceGroups/$RG/providers/Microsoft.App/jobs/$JOB?api-version=2025-07-01" --body @"$TMP/job.json" -o none
for i in {1..36}; do
  STATE=$(az containerapp job show "${A[@]}" -n "$JOB" --query properties.provisioningState -o tsv)
  echo "Provisioning: $STATE"
  case "$STATE" in Succeeded) break;; Failed|Canceled) stop "Job provisioning $STATE";; esac
  sleep 5
done
[[ "$STATE" == Succeeded ]] || stop 'Job provisioning not confirmed'
step run-document-path
EXEC=$(az containerapp job start "${A[@]}" -n "$JOB" --query name -o tsv)
[[ -n "$EXEC" ]] || stop 'No execution name returned'
echo "Execution: $EXEC"
for i in {1..100}; do
  STATE=$(az containerapp job execution show "${A[@]}" -n "$JOB" --job-execution-name "$EXEC" --query properties.status -o tsv)
  echo "Execution: $STATE"
  case "$STATE" in Succeeded|Failed|Stopped|Degraded|Canceled) break;; esac
  sleep 10
done
az containerapp job logs show "${A[@]}" -n "$JOB" --execution "$EXEC" --container documents --tail 70 | tee "$TMP/result.log" || echo 'Execution logs not yet available'
[[ "$STATE" == Succeeded ]] || stop "Document execution $STATE; see preceding error; FTS and preview untouched"
grep -q 'STAGE05_SYNTHETIC_DOCUMENT_PATH_PASS scope=' "$TMP/result.log" || stop 'Job succeeded but acceptance marker not observed; inspect Azure logs before claiming pass'
step result
printf '%s\n' 'STAGE05_SYNTHETIC_INTEGRATION_ACCEPTED (not production acceptance)' 'Real upload, tenant CDM, queue dispatch, validated CDR and malware-event gate remain closed.' "Log: $LOG"
git status --short
