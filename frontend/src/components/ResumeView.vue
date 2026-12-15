<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {api} from '../api'
import type {RecordItem} from '../types'
const records=ref<RecordItem[]>([]),error=ref(''),cached=ref(false)
const groups=[{kind:'profile',label:'个人简介'},{kind:'experience',label:'任职经历'},{kind:'work_project',label:'公司内项目'},{kind:'personal_project',label:'个人 GitHub 项目'},{kind:'skill',label:'技术技能'},{kind:'patent',label:'专利'},{kind:'certificate',label:'技术认证',type:'certification'},{kind:'certificate',label:'获奖记录',type:'award'},{kind:'certificate',label:'语言资格',type:'language'}]
function groupRecords(group:{kind:string,type?:string}){return records.value.filter(r=>r.kind===group.kind&&(!group.type||r.data.type===group.type||group.type==='certification'&&!r.data.type))}
function printResume(){
 // #ifdef H5
 window.print()
 // #endif
 // #ifndef H5
 uni.showToast({title:'请在 H5 版使用浏览器打印 / 保存 PDF',icon:'none'})
 // #endif
}
onMounted(async()=>{try{const r=await api('/public/resume');records.value=r.records;cached.value=r.cached}catch(e){error.value=(e as Error).message}})
</script>
<template><view class="row between no-print"><view><view class="heading">一份持续生长的简历。</view><text class="muted">汇总完整已发布档案 · {{cached?'已发布缓存版本':'当前实时档案'}}</text></view><button class="primary" @click="printResume">打印 / 保存 PDF ↗</button></view><view v-if="error" class="error">{{error}}</view><view class="card resume"><view class="resume-brand">CareerTwin / Beyond the Resume.</view><view v-for="g in groups" :key="g.label" class="resume-group"><template v-if="groupRecords(g).length"><view class="section-title">{{g.label}}</view><view v-for="r in groupRecords(g)" :key="r.id" class="entry"><view class="row between"><text class="title">{{r.title}}</text><text class="small muted">{{r.data.start}} {{r.data.end?'— '+r.data.end:''}}</text></view><view v-if="r.data.organization" class="small muted">{{r.data.organization}}</view><view class="body-text">{{r.body}}</view><view v-if="r.kind==='profile'&&r.data.education" class="small">教育背景：{{r.data.education}}</view><view v-if="r.data.github_url" class="small muted">GitHub：{{r.data.github_url}}</view><view v-if="r.data.contribution" class="small muted">个人贡献：{{r.data.contribution}}</view><text v-if="r.demo" class="small demo">演示资料，非真实履历</text></view></template></view><view v-if="!records.length" class="empty">尚无已发布简历资料。</view></view></template>
<style scoped>.resume{margin-top:24px;padding:36px 42px}.resume-brand{font-size:11px;letter-spacing:2px;color:#5288ba;border-bottom:2px solid #142e3c;padding-bottom:18px}.entry{padding:16px 0;border-bottom:1px solid #e8eef1;break-inside:avoid}.title{font-weight:650}.entry .body-text{margin:10px 0}.demo{color:#986a28}.resume-group>.section-title{margin-top:30px}@media(max-width:600px){.resume{padding:24px}}@media print{.no-print{display:none}.resume{border:0;padding:0;margin:0;box-shadow:none}.demo{color:#444}}
</style>
