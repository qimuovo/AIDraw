<script setup lang="ts">
import {
  ImagePlus,
  Images,
  PersonStanding,
  X,
  ArrowLeft,
  ArrowRight,
} from "lucide-vue-next";
import { api, img, useStudio } from "../store";
import { ref, computed } from "vue";
const emit = defineEmits(["pose"]);
const s = useStudio(),
  d = computed(() => s.draft),
  input = ref<HTMLInputElement>();
async function upload() {
  for (const f of Array.from(input.value!.files || [])) {
    const data = new FormData();
    data.append("file", f);
    s.add((await api.post("/uploads", data)).data.id);
  }
  input.value!.value = "";
}
let drag = 0;
function move(i: number, n: number) {
  const a = d.value.references;
  a.splice(i + n, 0, a.splice(i, 1)[0]);
}
</script>
<template>
  <div v-if="d.kind === 'edit'" class="stack">
    <div class="cluster">
      <input
        hidden
        ref="input"
        type="file"
        multiple
        accept="image/*"
        @change="upload"
      /><button @click="input?.click()"><ImagePlus />上传</button
      ><button
        @click="
          s.pick = true;
          $router.push('/gallery');
        "
      >
        <Images />选图</button
      ><button @click="emit('pose')" :class="{ on: d.pose }">
        <PersonStanding />{{ d.pose?.name || "姿势" }}
      </button>
    </div>
    <div class="refs" v-if="d.references.length">
      <div
        v-for="(r, i) in d.references"
        :key="i"
        draggable="true"
        @dragstart="drag = i"
        @dragover.prevent
        @drop.prevent="move(drag, i - drag)"
      >
        <img v-if="r" :src="img(r, true)" /><span v-else>缺失</span
        ><b>{{ i + 1 }}</b>
        <div>
          <button :disabled="!i" @click="move(i, -1)"><ArrowLeft /></button
          ><button @click="d.references.splice(i, 1)"><X /></button
          ><button
            :disabled="i === d.references.length - 1"
            @click="move(i, 1)"
          >
            <ArrowRight />
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
