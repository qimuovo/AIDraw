import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHashHistory } from "vue-router";
import App from "./App.vue";
import Studio from "./views/Studio.vue";
import Gallery from "./views/Gallery.vue";
import Tasks from "./views/Tasks.vue";
import Library from "./views/Library.vue";
import "./style.css";
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/", component: Studio },
    { path: "/gallery", component: Gallery },
    { path: "/tasks", component: Tasks },
    { path: "/library", component: Library },
    { path: "/:rest(.*)", redirect: "/" },
  ],
  scrollBehavior: () => ({ top: 0 }),
});
router.beforeEach((to) =>
  to.path === "/library" && matchMedia("(max-width: 850px)").matches
    ? "/"
    : true,
);
createApp(App).use(createPinia()).use(router).mount("#app");
