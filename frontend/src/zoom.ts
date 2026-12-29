import PhotoSwipe from "photoswipe";
import "photoswipe/style.css";
import { type Picture, img } from "./store";
export function zoom(rows: Picture[], p: Picture) {
  const data = rows.some((r) => r.id === p.id) ? rows : [p];
  new PhotoSwipe({
    dataSource: data.map((r) => ({
      src: img(r.id),
      width: r.width,
      height: r.height,
    })),
    index: data.findIndex((r) => r.id === p.id),
    wheelToZoom: true,
    loop: false,
    maxZoomLevel: 6,
    showHideAnimationType: "none",
  }).init();
}
