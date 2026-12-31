export interface Layer {
  id?: number;
  filename: string;
  name: string;
  weight: number;
  enabled: boolean;
  triggers: string;
  description?: string;
  position?: number;
}
export interface Pose {
  name: string;
  points: number[][];
}
export interface Book {
  loras: Layer[];
  templates: { id: number; name: string; body: string }[];
  categories: { id: number; name: string; words: string[]; mode: string }[];
  poses: { id: number; name: string; pose: Pose }[];
  presets: Record<string, number[][]>;
  bones: number[][];
  colors: string[];
}
export interface Task {
  result_id?: number;
  upscale_source?: number;
  id: number;
  status: string;
  message: string;
  keywords: string;
  completed: number;
  limit: number;
  prompt: string;
  created_at: string;
}
export interface Picture {
  id: number;
  filename: string;
  width: number;
  height: number;
  favorite: boolean;
  created_at: string;
  source: string;
  upscale?: { source_id: number | null; duration_ms: number };
  generation?: {
    parameters: Draft & { cards?: Record<string, string> };
    prompt: string;
    base_prompt: string;
    seed: string;
    duration_ms: number;
  };
}
export const defaults = (edit = false) => ({
  steps: edit ? 8 : 10,
  cfg: 1,
  sampler_name: "euler",
  scheduler: "simple",
  denoise: 1,
});
export const blank = () => ({
  kind: "text",
  keywords: "",
  mode: "light",
  rewrite_request: "",
  limit: 1,
  seed: "",
  size: [2560, 1440] as number[] | null,
  advanced: defaults(),
  references: [] as number[],
  pose: null as Pose | null,
  loras: [] as Layer[],
  deck: {} as Record<string, string[]>,
});
export type Draft = ReturnType<typeof blank>;
export const copy = <T>(val: T): T => JSON.parse(JSON.stringify(val));
