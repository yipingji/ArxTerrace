// Rebuild the static artwork with Node 18+, playwright-core and Chrome.
// Run from the project root with node tools/render-covers.cjs
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')

function render() {
  const images = []
  const W = 1224, H = 480, tau = Math.PI*2
  const {sin, cos, exp, pow, abs, sqrt, min, max, hypot} = Math
  let ctx, hue, seed
  const rand = () => (seed = Math.imul(1664525,seed)+1013904223 >>> 0) / 4294967296
  const ink = (h, l, a=1, s=96) => 'hsla('+h+','+s+'%,'+l+'%,'+a+')'
  const paint = (l,a=1,d=0) => ink(hue+d,l,a,hue===215?14:96)
  function glow(x,y,r,c,sy=1) {
    ctx.save()
    ctx.translate(x,y)
    ctx.scale(1,sy)
    const g=ctx.createRadialGradient(0,0,0,0,0,r)
    g.addColorStop(0,c)
    g.addColorStop(1,'transparent')
    ctx.fillStyle=g
    ctx.fillRect(-r,-r,r*2,r*2)
    ctx.restore()
  }
  function dot(x,y,r,c) {
    ctx.beginPath()
    ctx.arc(x,y,r,0,tau)
    ctx.fillStyle=c
    ctx.fill()
  }
  function line(points,c,w=1,fill=false) {
    ctx.beginPath()
    for (let i=0;i<points.length;i++) ctx.lineTo(...points[i])
    if (fill) {
      ctx.fillStyle=c
      ctx.closePath()
      ctx.fill()
    } else {
      ctx.lineWidth=w
      ctx.strokeStyle=c
      ctx.stroke()
    }
  }
  function glint(x,y,r,c) {
    glow(x,y,r*9,c)
    glow(x,y,r*5,c)
    dot(x,y,r,'rgba(255,255,255,.9)')
  }
  // Iridescent ribbons
  function ribbons() {
    function point(t,u,b) {
      const k=6.4*t+u*1.3+b
      const y=237+127*sin(k)+76*sin(10*t-3.4*u+0.7+b)+58*u+31*sin(t*4+u*5)
      return [215+1100*t,y]
    }
    for(let b of [2.3,0]) {
      const count=b ? 90:145
      for(let j=0;j<count;j++) {
        const u=j/count-.5
        const pts=Array.from({length:361},(_,i)=>point(i/360,u,b))
        const light=pow(.5+.5*cos(u*9-.35),3)
        const c=paint(54+light*13,(b?.09:.26)*(0.25+rand()),35*u*1.6+7)
        line(pts,c,.65+rand()*.7)
        if(j%4===0) line(pts,paint(49,.043,8+35*u),9)
        if(j%15===0) line(pts,paint(72,b?.13:.61,15*u),1.7)
        for(let i=0;i<20;i++) {
          const [x,y]=point(rand(),u,b)
          dot(x,y+(rand()-.5)*rand()*45,rand()*1.25,paint(75,rand()*.75,30*u))
        }
      }
    }
    for(let i=0;i<180;i++) {
      let [x,y]=point(rand(),rand()-.5,0)
      glint(x,y+(rand()-.5)*50,rand()*1.55,paint(66,.28,20))
    }
  }
  // Exploded orthogonal tensor
  function cubes() {
    const cells=[]
    for(let i=0;i<5;i++) for(let j=0;j<5;j++) for(let k=0;k<5;k++) {
      if (rand()<.09 && k>1) continue
      const d=(i+j+k)/12
      const explode=1+pow(d,4)*.8
      const a=43*explode,b=23*explode,h=49*explode
      const x=854+(i-j)*a,y=245+((i+j-4)*b-(k-2)*h)
      const size=.68+.25*rand()
      cells.push({x,y,size,z:i+j+k,k})
    }
    for(let i=0;i<50;i++) {
      let x=467+rand()*782
      cells.push({x,y:rand()*480,size:.04+rand()*.27,z:-1,k:rand()*4})
    }
    cells.sort((a,b)=>a.z-b.z)
    for(let {x,y,size,k} of cells) {
      const a=43*size,b=23*size,h=49*size
      const up=[x,y-h/2-b], lt=[x-a,y-h/2], rt=[x+a,y-h/2], ctr=[x,y-h/2+b]
      const lb=[x-a,y+h/2], rb=[x+a,y+h/2], bot=[x,y+h/2+b]
      const faces=[[lt,lb,bot,ctr],[ctr,bot,rb,rt],[up,rt,ctr,lt]]
      const l=(k*7+12)*(.5+rand()*.75)
      ctx.globalCompositeOperation='lighter'
      glow(x,y,a*2,paint(46,.18))
      ctx.globalCompositeOperation='source-over'
      faces.forEach((poly,n)=>{
        const lum=[.76,.39,1.31][n]*l
        const grad=ctx.createLinearGradient(x-a,y-h/2,x+a,y+h/2)
        grad.addColorStop(0,paint(min(lum*1.4,95),1,[-8,10,-13][n]))
        grad.addColorStop(1,paint(lum*.45,1,8))
        line(poly,grad,1,true)
        line([...poly,poly[0]],paint(77,.42),1.4)
      })
      ctx.globalCompositeOperation='lighter'
      if(rand()>.45) glint(...ctr,1.5*size,paint(75,.54))
    }
  }
  // Audio spectrogram through a suspended sheet of particles
  function audio() {
    for(let j=0;j<81;j++) {
      const u=j/80-.5
      let pts=[]
      for(let i=0;i<225;i++) {
        const t=i/225
        const x=210+t*1160+68*u
        const amplitude=200*exp(-pow((t-.64)*4,2))+90
        const y=256+u*173+amplitude*(
          .47*sin(13*t+u*4-.3)+.24*cos(23*t-5*u+1.7)+.14*cos(29*t+2*u)
        )
        const l=.5+.5*cos(9*t-9*u)
        const r=(1.1+u*.4+rand()*.43)*(l+.68)
        const c=paint(52+21*l,.23+rand()*.65,(.5-l)*18+5*u)
        if(rand()>.07) dot(x,y,r,c)
        if(rand()<.03) dot(x,y+(rand()-.5)*rand()*156,r*rand(),c)
        if(rand()<.008) glint(x,y,1.4,paint(62,.35))
        pts.push([x,y])
      }
      if(j%8===0) line(pts,paint(55,.35),1.35)
      line(pts,paint(50,.026),6)
    }
  }
  // A trefoil wrapped in a bundle of fine optic fibers
  function knot() {
    const parts=[]
    for(let j=0;j<230;j++) {
      const t=j*tau/230
      const point=(a,b)=>{
        let r=153+70*cos(3*a)+43*cos(b+6*a)
        const z=100*sin(3*a)+54*sin(b+6*a)
        let x=r*cos(2*a+.37),y=r*sin(2*a+.37)
        return [840+x*1.26,236+y*.86+z*.5,z*.86-y*.5]
      }
      const u=point(t,0)
      for (let k=0;k<68;k++){
        const b=k*tau/68, p=point(t,b), q=point(t+tau/230+.0015,b)
        parts.push({p,q,k,t,z:p[2]})
      }
    }
    parts.sort((a,b)=>a.z-b.z)
    for(let {p,q,k,t,z} of parts) {
      const l=.56+.39*sin(t*6+k*.185)
      const c=paint(44+24*l,(.58+.002*z)*(.2+.8*l),14-30*l)
      line([p.slice(0,2),q.slice(0,2)],c,k%8===0?2.3:1.1)
      line([p.slice(0,2),q.slice(0,2)],paint(46,.045*l),7)
      if(rand()<.054) dot(p[0],p[1],rand()*1.9,paint(80,l))
    }
  }
  function agents() {
    const nodes=[]
    const n=145
    for(let j=0;j<n;j++){
      const u=(j+.5)/n*2-1, a=j*2.4, v=sqrt(1-u*u),r=245*(.86+rand()*.2)
      nodes.push([854+1.14*r*v*cos(a),241+r*u, r*v*sin(a)])
    }
    for(let i=0;i<63;i++) nodes.push([440+rand()*790,rand()*H,rand()*200-140])
    nodes.sort((a,b)=>a[2]-b[2])
    for(let i=0;i<nodes.length;i++) {
      let [x,y,z]=nodes[i],l=(z+300)/550,r=(1.8+4*l)*(.5+rand()*.9)
      for(let j=i+1;j<nodes.length;j++) {
        let [x2,y2,z2]=nodes[j]
        if(hypot(x-x2,y-y2,z-z2)>138) continue
        const opacity=(.08+rand()*.57)*l
        line([[x,y],[x2,y2]],paint(62,opacity),1.3+rand())
        line([[x,y],[x2,y2]],paint(48,opacity*.15),6)
        if(rand()<.13) {
          const t=rand()
          glint(x*t+x2*(1-t),y*t+y2*(1-t),1.7,paint(60,.4))
        }
      }
      glow(x,y,r*11,paint(51,.66*l))
      glow(x,y,r*3,paint(53,.88*l))
      dot(x,y,r,paint(82,l))
      if(r>5) {
        glow(x,y,r*11,paint(49,.62*l),.035)
        dot(x,y,r*.56,'white')
      }
    }
  }
  function surface() {
    const point=(u,v)=>[842+269*u+165*v,261+128*v-69*u+115*(u*u-v*v)-102*cos(u*3+v*1.15)+37*sin(v*4+u*2)]
    for(let j=0;j<39;j++) {
      const v=j/19-1
      const pts=Array.from({length:81},(_,i)=>point(i/40-1,v))
      const l=.54+.38*sin(6*v+1)
      line(pts,paint(65,.68*l+.23,4),1.7)
      line(pts,paint(50,.09*l),8)
      for(let p of pts) {
        if(rand()<.42) dot(...p,1.42,paint(80,l))
        if(rand()<.022) glint(...p,1.5,paint(54,.43))
      }
    }
    for(let i=0;i<43;i++) {
      const u=i/21-1
      const pts=Array.from({length:76},(_,j)=>point(u,j/37.5-1))
      line(pts,paint(60,.76,-4),1.55)
    }
  }
  function silver() {
    for(let j=0;j<160;j++) {
      const u=j/159
      const pts=[]
      for(let i=0;i<=360;i++){
        const t=i/360*tau,r=50+182*u+56*cos(5*t+u*5)+32*sin(2*t-3*u)
        pts.push([868+r*1.25*cos(t)+30*sin(12*u),235+r*sin(t)])
      }
      line(pts,paint(72,.11+.36*pow(cos(u*13),4)),.64+rand()*.58)
      if(j%6===0) line(pts,paint(65,.035),9)
    }
  }
  const styles=[[264,ribbons],[172,cubes],[22,audio],[218,knot],[335,agents],[39,surface],[215,silver]]
  for(const [h,fn] of styles){
    hue=h
    seed=h*4020
    const canvas=document.createElement('canvas')
    canvas.width=W
    canvas.height=H
    ctx=canvas.getContext('2d')
    ctx.fillStyle='#080912'
    ctx.fillRect(0,0,W,H)
    ctx.globalCompositeOperation='lighter'
    glow(805,188,824,paint(30,.61))
    glow(920,239,381,paint(37,.44,6))
    glow(567,370,420,paint(28,.41,-15))
    for(let i=0;i<4600;i++) {
      const x=W*rand(),y=H*rand(),r=.5+pow(rand(),8)*1.25
      dot(x,y,r,paint(80,rand()*.36))
      if(i%30===0)glow(x,y,r*6,paint(50,.38))
    }
    const background=ctx.getImageData(0,0,W,H)
    fn()
    const frame=ctx.getImageData(0,0,W,H)
    for(let y=0;y<H;y++)for(let x=0;x<610;x++){
      const f=min(1,max(0,(x-368)/242)), a=f*f*(3-2*f)
      for(let i=(y*W+x)*4;i<(y*W+x)*4+3;i++)frame.data[i]=a*frame.data[i]+(1-a)*background.data[i]
    }
    ctx.putImageData(frame,0,0)
    ctx.globalCompositeOperation='source-over'
    const grad=ctx.createLinearGradient(0,0,W,0)
    for(let [t,a] of [[0,.89],[.26,.77],[.44,.38],[.56,.07],[.72,0],[1,.2]])grad.addColorStop(t,'rgba(7,7,14,'+a+')')
    ctx.fillStyle=grad
    ctx.fillRect(0,0,W,H)
    images.push(canvas.toDataURL('image/webp',.94))
  }
  return images
}

async function main(){
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || '/usr/bin/google-chrome'})
  try {
    const page=await browser.newPage({viewport:{width:1248,height:530}})
    const images=await page.evaluate(render)
    const out=path.join(__dirname,'..','covers')
    fs.mkdirSync(out,{recursive:true})
    images.forEach((img,i)=>fs.writeFileSync(path.join(out,(i+1)+'.webp'),Buffer.from(img.split(',')[1],'base64')))
    if(process.argv[2]){
      const names=['KV 缓存压缩','量化与低秩','多模态','记忆与状态','智能体','训练与分析','其他']
      await page.setContent('<style>body{background:#0d0e14;display:grid;grid-template-columns:repeat(3,400px);gap:16px}div{display:flex;align-items:center;padding-left:18px;border-radius:14px;height:157px;background-size:cover;color:white;font:600 21px sans-serif}</style>'+images.map((img,i)=>'<div style="background-image:url('+img+')">'+names[i]+'</div>').join(''))
      await page.screenshot({path:process.argv[2]})
    }
  } finally {
    await browser.close()
  }
}
main().catch(e=>{ console.error(e);process.exitCode=1 })
