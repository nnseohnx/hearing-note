import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// 개발 서버 설정.
// 브라우저는 항상 "/api..."로만 요청하고, 개발 서버가 그 요청을 Backend로 대신 전달한다(프록시).
// 그래서 화면 코드에는 Backend나 Core의 실제 주소가 들어가지 않는다.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendUrl = env.VITE_DEV_BACKEND_URL || "http://127.0.0.1:8080";

  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: {
        "/api": { target: backendUrl, changeOrigin: true },
      },
    },
  };
});
