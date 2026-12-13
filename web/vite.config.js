import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Resolves `import X from "icon:arrow-right"` to the matching lucide-react icon.
function iconPlugin() {
  const prefix = "icon:";
  return {
    name: "icon-imports",
    enforce: "pre",
    resolveId(id) {
      if (id.startsWith(prefix)) return "\0" + id;
    },
    load(id) {
      if (!id.startsWith("\0" + prefix)) return;
      const name = id.slice(prefix.length + 1).split("-").map((p) => p[0].toUpperCase() + p.slice(1)).join("");
      return `import * as L from "lucide-react";\nexport default L[${JSON.stringify(name)}] || L.Circle;`;
    },
  };
}

export default defineConfig({
  plugins: [iconPlugin(), react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("/node_modules/")) return;
          if (
            id.includes("/node_modules/react/") ||
            id.includes("/node_modules/react-dom/") ||
            id.includes("/node_modules/scheduler/")
          ) return "framework";
          if (
            id.includes("/node_modules/react-router/") ||
            id.includes("/node_modules/@remix-run/router/")
          ) return "routing";
          if (id.includes("/node_modules/lucide-react/")) return "icons";
        },
      },
    },
  },
});
