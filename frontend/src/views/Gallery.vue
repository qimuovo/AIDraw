<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from "vue";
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
let timer: number,
  seq = 0;
async function load(reset = true) {
  const id = ++seq;
  if (reset) page.value = 1;
  const res = await api.get("/history", {
    params: {
      page: page.value,
      q: q.value,
      kind: kind.value,
      favorite: favorite.value,
      old: old.value,
    },
  });
  if (id !== seq) return;
  items.value = reset ? res.data.items : [...items.value, ...res.data.items];
  total.value = res.data.total;
}
watch([q, kind, favorite, old], () => {
  clearTimeout(timer);
  timer = window.setTimeout(() => load(), 240);
});
watch(
  () => s.version,
  () => {
    if (page.value === 1) load();
  },
);

function removed(e: Event) {
  items.value = items.value.filter((p) => p.id !== (e as CustomEvent).detail);
  total.value--;
}
onMounted(() => {
  load();
  window.addEventListener("removed", removed);
});
onUnmounted(() => window.removeEventListener("removed", removed));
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
        <option value="uploaded">上传的图片</option></select
      ><button :class="{ on: favorite }" @click="favorite = !favorite">
        <Heart />收藏</button
      ><button @click="old = !old">{{ old ? "最早" : "最新" }}优先</button>
    </div>
    <div class="masonry">
      <article
        v-for="p in items"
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
    <button
      v-if="items.length < total"
      @click="
        page++;
        load(false);
      "
    >
      加载更多
    </button>
    <p v-if="!items.length">暂无匹配图片</p>
  </div>
</template>
