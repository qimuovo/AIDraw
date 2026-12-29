<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from "vue";
import Konva from "konva";
import { api, copy, useStudio, notify, type Pose } from "../store";
import Modal from "./Modal.vue";
const emit = defineEmits(["close"]);
const s = useStudio(),
  book = s.book;
const board = ref<HTMLDivElement>(),
  current = ref<Pose>(
    copy(s.draft.pose || { name: "站立", points: book.presets["站立"] }),
  );
let stage: Konva.Stage;
function paint(p: Pose) {
  current.value = copy(p);
  stage.destroyChildren();
  const layer = new Konva.Layer();
  stage.add(layer);
  const pts = current.value.points;
  const lines = book.bones.map(([a, b], i) => {
    const line = new Konva.Line({
      points: [...pts[a], ...pts[b]],
      stroke: book.colors[i],
      strokeWidth: 5,
      lineCap: "round",
    });
    layer.add(line);
    return line;
  });
  pts.forEach(([x, y], i) => {
    const dot = new Konva.Circle({
      x,
      y,
      radius: 6,
      fill: book.colors[i],
      stroke: "white",
      strokeWidth: 1,
      draggable: true,
      hitStrokeWidth: 18,
    });
    dot.on("dragmove", () => {
      const px = Math.round(Math.max(6, Math.min(354, dot.x()))),
        py = Math.round(Math.max(6, Math.min(534, dot.y())));
      dot.position({ x: px, y: py });
      pts[i] = [px, py];
      book.bones.forEach(([a, b], j) =>
        lines[j].points([...pts[a], ...pts[b]]),
      );
    });
    layer.add(dot);
  });
}
function preset(name: string) {
  paint({ name, points: book.presets[name] });
}
watch(board, (el) => {
  if (!el) return;
  const width = Math.min(
      340,
      window.innerWidth - 72,
      window.innerHeight * 0.54,
    ),
    k = width / 360;
  stage = new Konva.Stage({
    container: el,
    width,
    height: width * 1.5,
    scale: { x: k, y: k },
  });
  paint(current.value);
});
onBeforeUnmount(() => stage?.destroy());
async function save() {
  const name = prompt("姿势名称");
  if (name) {
    await api.put("/library/poses/0", { name, pose: current.value });
    notify("已保存");
  }
}
</script>
<template>
  <Modal title="摆个姿势" @close="emit('close')"
    ><div class="stack">
      <div class="cluster">
        <button
          v-for="(_, n) in book.presets"
          :class="{ on: current.name === n }"
          @click="preset(String(n))"
        >
          {{ n }}</button
        ><button v-for="p in s.book.poses" @click="paint(p.pose)">
          {{ p.name }}
        </button>
      </div>
      <div class="board" ref="board"></div>
      <div class="cluster">
        <button
          @click="
            s.draft.pose = null;
            emit('close');
          "
        >
          关闭姿势</button
        ><button class="desktop" @click="save">存入姿势库</button
        ><button
          class="primary"
          @click="
            s.draft.pose = current;
            emit('close');
          "
        >
          应用姿势
        </button>
      </div>
    </div></Modal
  >
</template>
