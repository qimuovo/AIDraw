"""Fixed image-space tiles. A pan only asks Tk for newly exposed tiles."""
from collections import OrderedDict

from PIL import Image, ImageTk

SIDE = 320
CAPACITY = 96  # ~38 MiB of RGBA pixels, plus Tk's display buffers


class TileLayer:
    def __init__(self, canvas):
        self.canvas = canvas
        self.tiles = OrderedDict()
        self.timer = None
        self.rect = None

    def clear(self):
        if self.timer is not None:
            self.canvas.after_cancel(self.timer)
            self.timer = None
        self.canvas.delete("tile")
        self.tiles.clear()
        self.rect = self.image = None

    def start(self, image, rect):
        self.clear()
        self.image = image
        self.rect = rect
        self.paint()

    def region(self, margin=0):
        x, y, width, height = self.rect
        c = self.canvas
        left, top = int(c.canvasx(0)) - x, int(c.canvasy(0)) - y
        right = min(width, left + c.winfo_width() + margin)
        bottom = min(height, top + c.winfo_height() + margin)
        for j in range(max(0, top-margin)//SIDE * SIDE, bottom, SIDE):
            for i in range(max(0, left-margin)//SIDE * SIDE, right, SIDE):
                yield (i, j)

    def paint(self):
        visible = list(self.region())
        self.capacity = max(CAPACITY, len(visible))
        for key in visible:
            self.ensure(key)
        if self.timer is None and len(visible) < CAPACITY:
            self.timer = self.canvas.after(16, self.prefetch)

    def prefetch(self):
        self.timer = None
        nearby = list(self.region(SIDE))
        if len(nearby) > CAPACITY:
            return
        for key in nearby:
            if key not in self.tiles:
                self.ensure(key)
                self.timer = self.canvas.after(2, self.prefetch)
                return

    def ensure(self, key):
        if key in self.tiles:
            self.tiles.move_to_end(key)
            return
        x, y, width, height = self.rect
        i, j = key
        right, bottom = min(i+SIDE, width), min(j+SIDE, height)
        sx, sy = self.image.width / width, self.image.height / height
        box = (i*sx, j*sy, min(self.image.width, right*sx), min(self.image.height, bottom*sy))
        tile = self.image.resize((right-i, bottom-j), Image.Resampling.LANCZOS, box=box)
        photo = ImageTk.PhotoImage(tile)
        item = self.canvas.create_image(x+i, y+j, anchor="nw", image=photo, tags="tile")
        self.tiles[key] = item, photo
        if len(self.tiles) > self.capacity:
            _, (old, _) = self.tiles.popitem(last=False)
            self.canvas.delete(old)
