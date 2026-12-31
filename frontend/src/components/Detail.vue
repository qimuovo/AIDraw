<script setup lang="ts">
import { computed, nextTick } from "vue";
import { Trash2, ImagePlus } from "lucide-vue-next";
import { useStudio, img, api } from "../store";
import Modal from "./Modal.vue";
import Upscale from "./Upscale.vue";
import Actions from "./Actions.vue";
import { zoom } from "../zoom";
const s = useStudio(),
  p = computed(() => s.detail!),
  g = computed(() => p.value.generation);
async function fullscreen() {
  const active = p.value;
  s.detail = undefined;
  await nextTick();
  zoom(s.recent, active, (id) => s.open(id));
}
async function remove() {
  if (
    !confirm(
      "永久删除这张图片的原文件、缩略图和生成记录？引用它的历史将缺少参考图，无法撤销。",
    )
  )
    return;
  const id = p.value.id;
  await api.delete("/images/" + id);
  window.dispatchEvent(new CustomEvent("removed", { detail: id }));
  s.detail = undefined;
  if (s.selected?.id === id) s.selected = undefined;
  s.draft.references = s.draft.references.filter((r) => r !== id);
  await s.sync();
}
</script>
<template>
  <Modal title="作品详情" wide @close="s.detail = undefined">
    <div class="detail">
      <img :src="img(p.id)" @click="fullscreen" />
      <div class="stack">
        <Actions :p="p" />
        <small
          >{{ p.width }} × {{ p.height }} ·
          {{ p.created_at.slice(0, 19).replace("T", " ") }}</small
        >
        <div v-if="p.upscale" class="line">
          <small
            >Real-ESRGAN x4plus ·
            {{ (p.upscale.duration_ms / 1000).toFixed(1) }} 秒</small
          >
          <button
            v-if="p.upscale.source_id"
            @click="s.open(p.upscale.source_id)"
          >
            查看原图
          </button>
          <small v-else>原图已删除</small>
        </div>
        <Upscale :key="p.id" :p="p" />
        <template v-if="g"
          ><h3>生成提示词</h3>
          <p class="prompt">{{ g.prompt }}</p>
          <details>
            <summary>原始关键词与参数</summary>
            <p>{{ g.parameters.keywords }}</p>
            <p>{{ g.parameters.rewrite_request }}</p>
            <p v-if="g.parameters.advanced">
              {{ g.parameters.advanced.steps }} 步 · CFG
              {{ g.parameters.advanced.cfg }} ·
              {{ g.parameters.advanced.sampler_name }} /
              {{ g.parameters.advanced.scheduler }} · 降噪
              {{ g.parameters.advanced.denoise }}
            </p>
            <p v-for="(v, k) in g.parameters.cards">{{ k }} · {{ v }}</p>
          </details>
          <small
            >{{ g.parameters.kind === "edit" ? "Qwen Omni" : "WinPic" }} · 种子
            {{ g.seed }}
            {{
              g.duration_ms
                ? " · " + (g.duration_ms / 1000).toFixed(1) + " 秒"
                : ""
            }}</small
          >
          <div
            v-for="l in g.parameters.loras.filter((l) => l.enabled)"
            class="card"
          >
            {{ l.name }} · {{ l.weight }} {{ l.triggers }}
          </div>
          <p v-if="g.parameters.pose">姿势 · {{ g.parameters.pose.name }}</p>
          <div class="strip">
            <template v-for="id in g.parameters.references"
              ><img v-if="id" :src="img(id, true)" @click="s.open(id)" /><small
                v-else
                >参考图已缺失</small
              ></template
            >
          </div></template
        >
        <div class="line">
          <button
            @click="
              s.add(p.id);
              $router.push('/');
            "
          >
            <ImagePlus />作为参考图</button
          ><button class="danger" @click="remove"><Trash2 />删除</button>
        </div>
      </div>
    </div></Modal
  >
</template>
