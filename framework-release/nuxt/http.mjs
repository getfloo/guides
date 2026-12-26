import {spawn} from 'node:child_process'
import {setTimeout as delay} from 'node:timers/promises'
const server=spawn('node',['.output/server/index.mjs'],{stdio:['ignore','ignore','inherit']})
try {
 for(const [path,marker] of [['/','<h1>Deployment receipt 46</h1>'],['/api/build','review-46'],['/probe.txt','review-46']]){
  let r
  for(let i=0;i<60&&!r;i++){
   try {r=await fetch('http://127.0.0.1:3100'+path)}catch{await delay(100)}
  }
  if(!r||r.status!==200||!(await r.text()).includes(marker))throw Error('failed '+path)
 }
 console.log('SSR, API and static asset all 200 with expected markers')
} finally {server.kill()}
