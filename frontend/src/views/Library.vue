<script setup lang="ts">
import { ref, computed } from "vue";
import { Pencil, Trash2, Plus } from "lucide-vue-next";
import { api, useStudio, copy, notify } from "../store";
import Modal from "../components/Modal.vue";
const s = useStudio();
const names = {
  loras: "LoRA",
  templates: "提示词模板",
  categories: "抽卡词库",
  poses: "姿势库",
};
const tab = ref<keyof typeof names>("loras"),
  q = ref("");
const item = ref<any>();
const rows = computed<any[]>(() =>
  s.book[tab.value].filter((r) =>
    JSON.stringify(r).toLowerCase().includes(q.value.toLowerCase()),
  ),
);
function edit(
  r: any = {
    id: 0,
    name: "",
    weight: 1,
    enabled: false,
    triggers: "",
    words: [],
    position: rows.value.length,
  },
) {
  item.value = copy(r);
  item.value.words = r.words?.join("、");
}
async function save() {
  const i = item.value,
    body = copy(i);
  if (tab.value === "categories")
    body.words = i.words
      .split(/[、，,\n]/)
      .map((w: string) => w.trim())
      .filter(Boolean);
  const { data } = await api.put("/library/" + tab.value + "/" + i.id, body);
  await s.sync();
  if (tab.value === "loras") {
    const prev = s.draft.loras.findIndex(
      (l) => l.id === data.id || l.filename === i.filename,
    );
    const fresh = s.book.loras.find((l) => l.id === data.id)!;
    if (prev < 0) s.draft.loras.push(copy(fresh));
    else s.draft.loras[prev] = copy(fresh);
  }
  item.value = null;
  notify("已保存");
}
async function remove(r: any) {
  if (!confirm("永久删除「" + r.name + "」配置？不会删除模型文件，无法撤销。"))
    return;
  await api.delete("/library/" + tab.value + "/" + r.id);
  if (tab.value === "loras")
    s.draft.loras = s.draft.loras.filter(
      (l) => l.id !== r.id && l.filename !== r.filename,
    );
  if (tab.value === "categories") delete s.draft.deck[r.name];
  await s.sync();
}
</script>
<template>
  <div class="stack desktop">
    <div class="line">
      <h1>素材管理</h1>
      <button v-if="tab !== 'poses'" class="primary" @click="edit()">
        <Plus />新增{{ names[tab] }}
      </button>
    </div>
    <div class="line">
      <div class="tabs">
        <button
          v-for="(name, key) in names"
          :class="{ on: tab === key }"
          @click="
            tab = key;
            q = '';
          "
        >
          {{ name }}
        </button>
      </div>
      <input class="search" v-model="q" placeholder="搜索素材" />
    </div>
    <small v-if="tab === 'poses'">在图生图的姿势编辑器中保存自定义姿势</small>
    <section class="panel line" v-for="r in rows" :key="r.id">
      <div class="stack">
        <h3>
          {{ r.name }}
          <small v-if="tab === 'loras'"
            >权重 {{ r.weight }} · 默认{{ r.enabled ? "开启" : "关闭" }}</small
          >
        </h3>
        <p>
          {{ r.filename || r.body || r.words?.join(" · ") || r.pose?.name }}
        </p>
        <small v-if="r.filename"
          >匹配词 {{ r.triggers || "无" }}　{{ r.description }}</small
        >
      </div>
      <div class="cluster">
        <button @click="edit(r)"><Pencil />编辑</button
        ><button class="danger" @click="remove(r)"><Trash2 /></button>
      </div>
    </section>
    <Modal v-if="item" :title="names[tab]" @close="item = null"
      ><form class="stack" @submit.prevent="save">
        <label>名称<input required v-model.trim="item.name" /></label>
        <template v-if="tab === 'loras'"
          ><label
            >模型相对文件名<input
              required
              v-model.trim="item.filename"
              placeholder="model.safetensors"
          /></label>
          <div class="pair">
            <label
              >默认权重<input
                type="number"
                step="any"
                min="-100"
                max="100"
                required
                v-model.number="item.weight" /></label
            ><label
              >排序<input type="number" v-model.number="item.position"
            /></label>
          </div>
          <label
            >匹配词<input
              v-model="item.triggers"
              placeholder="多个用逗号分隔" /></label
          ><label>备注<input v-model="item.description" /></label
          ><label
            ><input type="checkbox" v-model="item.enabled" />默认启用</label
          ></template
        >
        <label v-if="tab === 'categories'"
          >词条 · 顿号或换行分隔<textarea
            required
            rows="5"
            v-model="item.words"
          />
        </label>
        <label v-if="tab === 'templates'"
          >模板 · 支持 {主体} 变量<textarea
            required
            rows="6"
            v-model="item.body"
          />
        </label>
        <button class="primary">保存</button>
      </form></Modal
    >
  </div>
</template>
