import {readFileSync,readdirSync} from 'node:fs'
import assert from 'node:assert/strict'
const root=new URL('../frontend/',import.meta.url)
const read=(p)=>readFileSync(new URL(p,root),'utf8')
const pkg=JSON.parse(read('package.json'))
assert(pkg.scripts['build:h5']&&pkg.scripts['build:mp-weixin'])
const pages=JSON.parse(read('src/pages.json'))
assert.equal(pages.pages[0].path,'pages/index/index')
JSON.parse(read('src/manifest.json'));JSON.parse(read('tsconfig.json'))
const index=read('src/pages/index/index.vue')
for(const id of ['home','projects','graph','match','chat'])assert(index.includes(`id:'${id}'`))
for(const file of readdirSync(new URL('src/components/',root))){
 const source=read('src/components/'+file)
 assert(source.includes('<template>')&&source.includes('</template>'),file)
 assert(!/v-html|eval\(|new Function/.test(source),file+' contains unsafe HTML/evaluation')
}
assert(read('src/api.ts').includes('uni.request'))
console.log('Frontend source checks passed (JSON/routes/components/security). Not a compiler/build test.')
