<script setup lang="ts">
import {ref,onMounted,computed} from 'vue'
import {api} from '../api'
import type {RecordItem} from '../types'
const patents=ref<RecordItem[]>([]),certificates=ref<RecordItem[]>([]),error=ref('')
const groups=computed(()=>[{title:'已授权专利 · 第一发明人',rows:patents.value.filter(r=>r.data.status?.startsWith('已授权'))},{title:'审查中专利 · 第一发明人',rows:patents.value.filter(r=>r.data.status?.includes('审查中'))},{title:'内部提案 · 撰写中',rows:patents.value.filter(r=>r.data.type==='proposal')},{title:'技术认证',rows:certificates.value.filter(r=>!r.data.type||r.data.type==='certification')},{title:'获奖记录',rows:certificates.value.filter(r=>r.data.type==='award')},{title:'语言资格',rows:certificates.value.filter(r=>r.data.type==='language')}])
function copy(url:string){if(/^https:\/\//.test(url))uni.setClipboardData({data:url})}
onMounted(async()=>{try{[patents.value,certificates.value]=await Promise.all([api('/public/patents'),api('/public/certificates')])}catch(e){error.value=(e as Error).message}})
</script>
<template><view class="heading">专利、认证与获奖</view><view class="muted">依据本人提供的最新简历发布，法律状态与证书未作外部核验；审查中及提案不计为已授权成果。</view><view v-if="error" class="error">{{error}}</view><view v-for="group in groups" :key="group.title"><view class="section-title">{{group.title}}</view><view v-for="r in group.rows" :key="r.id" class="card"><text class="tag">{{r.data.status||'简历记载'}}</text><view class="section-title">{{r.title}}</view><view>{{r.body}}</view><view class="muted">{{[r.data.date,r.data.issuer].filter(Boolean).join(' · ')}}</view><view><text v-for="s in r.data.skills" :key="s" class="tag">{{s}}</text></view><button v-if="r.data.verification_url" @click="copy(r.data.verification_url)">复制公开验证链接 ↗</button></view><view v-if="!group.rows.length" class="card empty">暂无已发布的{{group.title}}记录。</view></view></template>
