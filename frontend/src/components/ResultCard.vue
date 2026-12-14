<template>
  <div class="result-card">
    <img :src="result.annotated_image || thumbUrl" :alt="result.filename" />
    <div class="result-info">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <span class="score" :class="result.score > 0.7 ? 'score-high' : result.score > 0.4 ? 'score-mid' : 'score-low'">
          {{ (result.score * 100).toFixed(1) }}%
        </span>
        <span class="badge badge-info">{{ classLabel(result.label) }}</span>
      </div>
      <div style="font-size:0.82rem;color:var(--text-muted);margin-top:6px">{{ result.filename }}</div>
      <div v-if="result.timestamp" style="font-size:0.8rem;color:var(--primary-light);margin-top:2px">⏱ {{ result.timestamp }}</div>
      <div v-if="result.ocr_text" style="font-size:0.8rem;color:var(--primary-light);margin-top:4px">
        OCR: {{ result.ocr_text.substring(0, 50) }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { getThumbUrl, classLabel } from '../utils'

const props = defineProps({
  result: { type: Object, required: true }
})

const thumbUrl = computed(() => getThumbUrl(props.result.image_path))
</script>
