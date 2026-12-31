<script setup lang="ts">
import { ref, computed, nextTick, watch, onMounted, onUnmounted } from "vue";
import { Heart, Expand, Check } from "lucide-vue-next";
import { api, img, useStudio, type Picture } from "../store";
import { zoom } from "../zoom";
const s = useStudio(),
  q = ref(""),
  kind = ref(""),
  favorite = ref(false),
  old = ref(false),
  page = ref(1),
  total = ref(0),
  items = ref<Picture[]>([]);

const sentinel = ref<HTMLElement>();
const loading = ref(false),
  failed = ref(false);
const width = ref(window.innerWidth);
function resize() {
  width.value = window.innerWidth;
}
const columns = computed(() => {
  const count = width.value <= 850 ? 2 : width.value <= 1100 ? 3 : 4;
  const groups = Array.from({ length: count }, () => [] as Picture[]);
  const heights = Array(count).fill(0);
  for (const item of items.value) {
    const i = heights.indexOf(Math.min(...heights));
    groups[i].push(item);
    heights[i] += item.height / item.width + 0.05;
  }
  return groups;
});
let timer: number,
  seq = 0;
const observer = new IntersectionObserver(
  (entries) => {
    if (entries.some((e) => e.isIntersecting)) load();
  },
  { rootMargin: "0px 0px 480px 0px" },
);
async function load(reset = false) {
  if (!reset && (loading.value || items.value.length >= total.value)) return;
  const id = ++seq;
  const target = reset ? 1 : page.value + 1;
  loading.value = true;
  failed.value = false;
  observer.disconnect();
  try {
    const { data } = await api.get("/history", {
      params: {
        page: target,
        q: q.value,
        kind: kind.value,
        favorite: favorite.value,
        old: old.value,
      },
    });
    if (id !== seq) return;
    const known = new Set(reset ? [] : items.value.map((p) => p.id));
    items.value = reset
      ? data.items
      : items.value.concat(data.items.filter((p: Picture) => !known.has(p.id)));
    total.value = data.items.length ? data.total : items.value.length;
    page.value = target;
  } catch {
    if (id === seq) failed.value = true;
  } finally {
    if (id === seq) {
      loading.value = false;
      await nextTick();
      if (sentinel.value && !failed.value && items.value.length < total.value)
        observer.observe(sentinel.value);
    }
  }
}
watch([q, kind, favorite, old], () => {
  clearTimeout(timer);
  observer.disconnect();
  ++seq;
  page.value = 0;
  loading.value = true;
  timer = window.setTimeout(() => load(true), 240);
});
watch(
  () => s.version,
  () => {
    if (page.value === 1 && !loading.value) load(true);
  },
);
function removed(e: Event) {
  const before = items.value.length;
  items.value = items.value.filter((p) => p.id !== (e as CustomEvent).detail);
  total.value -= before - items.value.length;
}
onMounted(() => {
  load(true);
  window.addEventListener("resize", resize);
  window.addEventListener("removed", removed);
});
onUnmounted(() => {
  ++seq;
  clearTimeout(timer);
  observer.disconnect();
  window.removeEventListener("removed", removed);
  window.removeEventListener("resize", resize);
});
</script>
<template>
  <div class="stack">
    <div class="line">
      <h1>
        {{ s.pick ? "选择参考图" : "图片画廊" }} <small>{{ total }}</small>
      </h1>
      <button
        v-if="s.pick"
        class="primary"
        @click="
          s.pick = false;
          $router.push('/');
        "
      >
        完成 · {{ s.draft.references.length }}
      </button>
    </div>
    <div class="filters">
      <input placeholder="搜索提示词、关键词或文件名" v-model="q" /><select
        v-model="kind"
      >
        <option value="">全部作品</option>
        <option value="text">文生图</option>
        <option value="edit">图生图</option>
        <option value="upscale">高清放大</option>
        <option value="uploaded">上传的图片</option></select
      ><button :class="{ on: favorite }" @click="favorite = !favorite">
        <Heart />收藏</button
      ><button @click="old = !old">{{ old ? "最早" : "最新" }}优先</button>
    </div>
    <div class="masonry">
      <div v-for="(col, index) in columns" :key="index">
        <article
          v-for="p in col"
          :key="p.id"
          @click="s.pick ? s.add(p.id) : s.open(p.id)"
        >
          <img
            :src="img(p.id, true)"
            loading="lazy"
            :style="{ aspectRatio: p.width + '/' + p.height }"
            :alt="p.filename"
          />
          <button @click.stop="s.favorite(p)">
            <Heart :class="{ liked: p.favorite }" /></button
          ><button @click.stop="zoom(items, p)"><Expand /></button
          ><Check
            v-if="s.pick && s.draft.references.includes(p.id)"
            class="check"
          />
        </article>
      </div>
    </div>
    <div
      ref="sentinel"
      aria-live="polite"
      class="flex justify-center text-slate-400 py-2"
    >
      <button v-if="failed" @click="load(page <= 1)">加载失败，点击重试</button>
      <span v-else-if="loading">正在加载…</span>
      <span v-else-if="!items.length">暂无匹配图片</span>
    </div>
  </div>
</template>
