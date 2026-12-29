<script setup lang="ts">
import {
  DialogRoot,
  DialogPortal,
  DialogOverlay,
  DialogContent,
  DialogTitle,
  DialogClose,
} from "reka-ui";
import { X } from "lucide-vue-next";
defineProps<{ title: string }>();
defineEmits(["close"]);
</script>
<template>
  <DialogRoot :open="true" @update:open="$emit('close')"
    ><DialogPortal
      ><DialogOverlay class="shade" /><DialogContent
        class="modal"
        :aria-describedby="undefined"
        @open-auto-focus.prevent
        ><header class="line">
          <DialogTitle>{{ title }}</DialogTitle
          ><DialogClose aria-label="关闭"><X /></DialogClose>
        </header>
        <slot /></DialogContent></DialogPortal
  ></DialogRoot>
</template>
