<script setup lang="ts">
import { Expand, WandSparkles, ChevronRight } from "lucide-vue-next";
import Actions from "./Actions.vue";
import { img, useStudio } from "../store";
import { zoom } from "../zoom";
const s = useStudio();
</script>
<template>
  <div class="stage stack">
    <section class="panel result stack">
      <div class="line">
        <h3>画面预览</h3>
        <small
          >{{ s.selected?.width }} × {{ s.selected?.height }}
          <button
            v-if="s.selected"
            class="ghost"
            title="全屏"
            @click="zoom(s.recent, s.selected)"
          >
            <Expand /></button
        ></small>
      </div>
      <div class="screen">
        <img
          v-if="s.selected"
          :src="img(s.selected.id)"
          @click="s.open(s.selected.id)"
          alt="查看图片详情"
        />
        <div v-else class="center stack">
          <WandSparkles />输入提示词，开始第一次创作
        </div>
      </div>
      <div v-if="s.active.length" class="progress">
        <span
          >{{ s.active[0].message || "排队中" }} · 已生成
          {{ s.active[0].completed }} 张</span
        >
        <details v-if="s.active[0].prompt">
          <summary>本轮提示词</summary>
          {{ s.active[0].prompt }}
        </details>
      </div>
      <Actions v-if="s.selected" :p="s.selected" />
    </section>
    <section>
      <div class="line">
        <h3>最近生成</h3>
        <RouterLink class="accent" to="/gallery" @click="s.pick = false"
          >全部作品 <ChevronRight
        /></RouterLink>
      </div>
      <div class="strip">
        <img
          v-for="p in s.recent"
          :key="p.id"
          :class="{ chosen: s.selected?.id === p.id }"
          :src="img(p.id, true)"
          loading="lazy"
          @click="s.selected = p"
          @dblclick="s.open(p.id)"
        />
      </div>
    </section>
  </div>
</template>
