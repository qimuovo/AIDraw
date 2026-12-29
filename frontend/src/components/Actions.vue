<script setup lang="ts">
import { Heart, Download, RefreshCw, CopyPlus } from "lucide-vue-next";
import { type Picture, useStudio, img } from "../store";
const s = useStudio();
defineProps<{ p: Picture }>();
</script>
<template>
  <div class="actions line">
    <button aria-label="收藏" @click="s.favorite(p)">
      <Heart :class="{ liked: p.favorite }" /></button
    ><template v-if="p.source === 'generated'"
      ><button @click="s.repeat(p.id, false)"><RefreshCw />再来一张</button
      ><button @click="s.repeat(p.id, true)">
        <CopyPlus />一键复刻
      </button></template
    ><a
      class="btn"
      title="下载原图"
      :href="img(p.id) + '?download=true'"
      download
      ><Download
    /></a>
  </div>
</template>
