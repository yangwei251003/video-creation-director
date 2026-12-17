(()=>{
 const {components,seconds,duration}=window.starterData
 const q=s=>document.querySelector('#desk '+s)
 function list(){
  const key=q('#look').value.trim().toLowerCase()
  const cards=components.filter(x=>[x.id,x.title,...x.categories].join(' ').toLowerCase().includes(key))
  q('#count').textContent=cards.length+' / '+components.length
  q('#verified-list').replaceChildren(...cards.map(x=>{
   const article=document.createElement('article'),img=new Image(),open=document.createElement('a'),source=document.createElement('a')
   img.src=x.preview;img.loading='lazy';img.alt=''
   open.href='Starter/'+x.bundle_relative+'/files/index.html'
   open.textContent=x.title+' ↗'
   source.href=x.source_url;source.textContent=x.license+' · 源码'
   article.append(img,open,source)
   return article
  }))
 }
 q('#look').oninput=list;list()
 const video=q('#coverage video')
 function point(label,t,review=false){
  const button=document.createElement('button')
  button.textContent=label;button.style.background=review?'#fee1a4':'#b9edce'
  button.onclick=()=>{
   video.pause()
   if(video.readyState>=1)video.currentTime=t
   else {
    video.onloadedmetadata=()=>{video.currentTime=t}
    video.preload='auto'
    video.load()
   }
   q('#coverage output').textContent=(review?'待人工检查 · ':'抽样帧 · ')+t.toFixed(2)+' 秒'
  }
  q('#bar').append(button)
 }
 seconds.forEach((t,i)=>{
  point(t+'s',t)
  const end=seconds[i+1]??duration
  if(end>t)point('补看',(t+end)/2,true)
 })
 const style=q('#lesson select')
 style.onchange=()=>q('#lesson p').textContent=[
  '用宽河道进入窄桥的流量变化表示瓶颈。先猜排队从哪里开始，再揭示桥宽。',
  '每秒放入两个方块，出口每秒只放行一个。看堆积高度随时间变化。',
  '在同一坐标系画累计到达与累计处理曲线，两条线的竖向距离就是队长。',
  '角色轮流接单和打包。给玩家一台加速器，让他判断加快接单还是打包能消除积压。'
 ][style.selectedIndex]
 style.onchange()
 const slider=q('#ratio input')
 slider.oninput=()=>document.querySelectorAll('#ratio video').forEach(v=>{
  const seek=()=>{v.pause();v.currentTime=v.duration*slider.value/100}
  if(v.readyState)seek()
  else{v.onloadedmetadata=seek;v.preload='auto';v.load()}
 })
})()
