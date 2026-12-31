<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import {
  Sparkles,
  Images,
  Layers3,
  Box,
  Radio,
  ScanLine,
} from "lucide-vue-next";
import { api, useStudio, toast } from "./store";
import Modal from "./components/Modal.vue";
import Detail from "./components/Detail.vue";
const mobile = matchMedia("(max-width: 850px)");
const compact = ref(mobile.matches);
function resize() {
  compact.value = mobile.matches;
}
mobile.addEventListener("change", resize);
onUnmounted(() => mobile.removeEventListener("change", resize));
const s = useStudio(),
  online = ref(false),
  qr = ref(false);
const status = ref({ address: "", comfy: false, ollama: false });
const links = [
  ["/", "创作", Sparkles],
  ["/gallery", "画廊", Images],
  ["/tasks", "任务", Layers3],
  ["/library", "素材管理", Box],
] as const;
async function check() {
  status.value = (await api.get("/status")).data;
}
function connect() {
  const ws = new WebSocket(
    (location.protocol === "https:" ? "wss://" : "ws://") +
      location.host +
      "/api/v1/ws",
  );
  ws.onmessage = () => {
    online.value = true;
    s.sync();
  };
  ws.onclose = () => {
    online.value = false;
    setTimeout(connect, 2500);
  };
}
onMounted(() => {
  connect();
  check();
  setInterval(check, 30000);
});
</script>
<template>
  <header class="top">
    <div class="brand"><img src="/logo.png" alt="" class="logo" />AIDraw</div>
    <Teleport to="body" :disabled="!compact"
      ><nav>
        <RouterLink
          v-for="[path, name, icon] in links"
          :key="path"
          :to="path"
          :class="{ desktop: path === '/library' }"
          @click="s.pick = false"
          ><component :is="icon" />{{ name
          }}<b v-if="path === '/tasks' && s.active.length">{{
            s.active.length
          }}</b></RouterLink
        >
      </nav></Teleport
    >
    <div class="cluster">
      <small><i :class="{ ok: status.comfy }" />ComfyUI</small
      ><small><i :class="{ ok: status.ollama }" />Ollama</small
      ><button
        title="设备连接"
        @click="
          qr = true;
          check();
        "
      >
        <ScanLine />
      </button>
    </div>
  </header>
  <main><RouterView /></main>
  <Modal v-if="qr" title="设备连接" @close="qr = false"
    ><div class="stack center">
      <img width="185" :src="'/api/v1/qr'" />{{ status.address }}
      <p>
        <Radio /> {{ online ? "实时同步已连接" : "正在重连" }} ·
        同一网络扫码访问
      </p>
      <small>未启用密码，请仅在可信网络使用。</small>
    </div></Modal
  >
  <Detail v-if="s.detail" />
  <div class="toast" v-if="toast">{{ toast }}</div>
</template>
