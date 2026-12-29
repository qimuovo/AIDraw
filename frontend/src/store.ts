import { defineStore } from "pinia";
import { ref, computed, watch } from "vue";
import axios from "axios";
export const api = axios.create({ baseURL: "/api/v1" });
export const img = (id: number, small = false) =>
  "/api/v1/images/" + id + (small ? "?thumb=true" : "");
import {
  blank,
  copy,
  defaults,
  type Draft,
  type Picture,
  type Task,
  type Book,
} from "./models";
export * from "./models";
export const toast = ref("");
let timer: number;
export function notify(s: string) {
  toast.value = s;
  clearTimeout(timer);
  timer = window.setTimeout(() => (toast.value = ""), 4500);
}
api.interceptors.response.use(
  (r) => r,
  (e) => {
    let d = e.response?.data?.detail;
    notify(Array.isArray(d) ? d[0].msg : d || "连接失败，请检查服务");
    return Promise.reject(e);
  },
);
export const useStudio = defineStore("studio", () => {
  const book = ref<Book>({
    loras: [],
    templates: [],
    categories: [],
    poses: [],
    presets: {},
    bones: [],
    colors: [],
  });
  const recent = ref<Picture[]>([]),
    tasks = ref<Task[]>([]),
    detail = ref<Picture>(),
    version = ref(0);
  const active = computed(() =>
    tasks.value.filter((t) =>
      ["running", "queued", "stopping"].includes(t.status),
    ),
  );
  const key = "aidraw-v2";
  const draft = ref<Draft>(
    JSON.parse(localStorage.getItem(key) || "null") || blank(),
  );
  const selected = ref<Picture>(),
    pick = ref(false),
    busy = ref(false);
  watch(draft, (v) => localStorage.setItem(key, JSON.stringify(v)), {
    deep: true,
  });
  let first = true;
  async function sync() {
    const [b, h, t] = await Promise.all([
      api.get("/library"),
      api.get("/history"),
      api.get("/tasks"),
    ]);
    book.value = b.data;
    tasks.value = t.data;
    const before = recent.value[0]?.id;
    recent.value = h.data.items.filter(
      (p: Picture) => p.source === "generated",
    );
    if (first && !localStorage.getItem(key))
      draft.value.loras = copy(book.value.loras);
    first = false;
    if (!selected.value || before !== recent.value[0]?.id)
      selected.value = recent.value[0];
    else
      selected.value =
        recent.value.find((p) => p.id === selected.value?.id) ??
        recent.value[0];
    version.value++;
  }
  async function submit(data = draft.value) {
    if (busy.value) return;
    let job = copy(data);
    if (!job.keywords.trim()) return notify("请先填写提示词");
    if (job.kind === "text") {
      job.references = [];
      job.pose = null;
    } else {
      job.loras = [];
      if (!job.pose && !job.references.length)
        return notify("请添加参考图或姿势");
    }
    if (job.references.some((id) => id == null))
      return notify("请先移除或替换缺失的参考图");
    busy.value = true;
    try {
      const r = await api.post("/tasks", job);
      notify("任务 #" + r.data.id + " 已加入队列");
      await sync();
    } finally {
      busy.value = false;
    }
  }
  async function open(id: number) {
    detail.value = (await api.get("/history/" + id)).data;
  }
  async function repeat(id: number, restore: boolean) {
    const g: Picture["generation"] = (await api.get("/history/" + id)).data
      .generation;
    if (!g) return notify("该图没有生成参数");
    const d = {
      ...blank(),
      ...g.parameters,
      advanced: g.parameters.advanced ?? defaults(g.parameters.kind === "edit"),
      keywords: g.base_prompt || g.prompt,
      seed: restore ? g.seed : "",
      limit: 1,
      mode: "raw",
      deck: {},
    };
    if (restore) {
      draft.value = d;
      detail.value = undefined;
      location.hash = "/";
      notify("已回填，可编辑后手动生成");
    } else await submit(d);
  }
  async function favorite(p: Picture) {
    p.favorite = (await api.post("/images/" + p.id + "/favorite")).data;
    if (selected.value?.id === p.id) selected.value.favorite = p.favorite;
    await sync();
  }
  function add(id: number) {
    const d = draft.value;
    if (d.references.length + Number(!!d.pose) >= 10)
      return notify("最多 10 张（含姿势）");
    if (d.kind !== "edit") {
      d.kind = "edit";
      d.size = null;
      d.advanced = defaults(true);
    }
    d.references.push(id);
    detail.value = undefined;
    notify("已添加为图 " + d.references.length);
  }
  return {
    book,
    recent,
    tasks,
    detail,
    draft,
    active,
    selected,
    version,
    busy,
    pick,
    sync,
    submit,
    open,
    repeat,
    favorite,
    add,
  };
});
