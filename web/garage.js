(() => {
  "use strict";

  // Original, proportion-based models. Axes are longitudinal, vertical and lateral.
  const designs = {
    vf5: {l:3.97, w:1.72, h:1.58, wheels:2.51, radius:.315, hood:-.57, roofFront:-.28, roofBack:.68, tail:.9, paint:[231,131,61], darkRoof:true, spokes:5},
    vf6: {l:4.24, w:1.83, h:1.58, wheels:2.73, radius:.337, hood:-.51, roofFront:-.13, roofBack:.52, tail:.9, paint:[64,163,169], darkRoof:false, spokes:5},
    vf8: {l:4.75, w:1.93, h:1.67, wheels:2.95, radius:.363, hood:-.46, roofFront:-.12, roofBack:.48, tail:.91, paint:[150,56,66], darkRoof:false, spokes:7},
  };
  const rubber=[37,42,45], tread=[24,29,31], trim=[44,56,61], glass=[41,73,85];
  const silver=[170,184,189], hub=[84,98,106], white=[228,245,243], rearLamp=[224,53,57];
  const tau=Math.PI*2;
  const lerp=(a,b,t)=>a+(b-a)*t;
  const mix=(a,b,t)=>a.map((v,i)=>lerp(v,b[i],t));
  const sub=(a,b)=>a.map((v,i)=>v-b[i]);
  const dot=(a,b)=>a.reduce((sum,v,i)=>sum+v*b[i],0);
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const unit=a=>{const len=Math.hypot(...a)||1;return a.map(v=>v/len)};
  const shade=(c,k)=>c.map(v=>v*k);

  function buildMesh(d) {
    const faces=[];
    const triangle=(a,b,c,color,finish=0)=>faces.push({points:[a,b,c],color,finish,
      normal:unit(cross(sub(b,a),sub(c,a)))});
    function quad(a,b,c,e,color,finish=0) {
      triangle(a,b,c,color,finish);
      triangle(a,c,e,color,finish);
    }
    function grid(rows,color,finish=0) {
      for(let i=1;i<rows.length;i++){
        for(let j=1;j<rows[i].length;j++){
          quad(rows[i-1][j-1],rows[i][j-1],rows[i][j],rows[i-1][j],color,finish);
        }
      }
    }
    function tube(a,b,r,color,sides=8) {
      const axis=unit(sub(b,a));
      const u=unit(cross(axis,Math.abs(axis[1])>.85?[0,0,1]:[0,1,0]));
      const v=cross(axis,u);
      const ring=p=>Array.from({length:sides+1},(_,i)=>p.map((x,k)=>
        x+r*(u[k]*Math.cos(tau*i/sides)+v[k]*Math.sin(tau*i/sides))));
      grid([ring(a),ring(b)],color);
    }
    function ellipsoid(center,radii,color) {
      const rows=Array.from({length:9},(_,i)=>Array.from({length:19},(_,j)=>{
        const phi=Math.PI*(i/8-.5), theta=tau*j/18;
        return [center[0]+radii[0]*Math.cos(phi)*Math.cos(theta),
                center[1]+radii[1]*Math.sin(phi),center[2]+radii[2]*Math.cos(phi)*Math.sin(theta)];
      }));
      grid(rows,color,1);
    }
    const L=d.l/2, W=d.w/2, H=d.h, R=d.radius;
    const axles=[-d.wheels/2,d.wheels/2];
    // Narrow the end sections and lift the beltline gently toward the tail.
    const breadth=t=>W*(1-.17*Math.pow(Math.abs(t),5));
    const belt=t=>H*(.644+.042*t-.065*Math.pow(Math.max(0,-t),3));
    const arch=x=>{
      const dx=Math.min(...axles.map(ax=>Math.abs(x-ax)));
      return dx<R+.048?Math.max(.235,R+Math.sqrt((R+.048)**2-dx**2)):.235;
    };
    const side=(t,y,s,offset=0)=>[t*L,y,s*(breadth(t)+offset)];
    const top=(t,z)=>[t*L,belt(t)+.043*(1-z*z),breadth(t)*.92*z];
    const sections=Array.from({length:81},(_,i)=>-1+2*i/80);
    for(const s of [-1,1]) {
      const lower=[],panels=[],shoulder=[],deck=[];
      for(const t of sections) {
        const base=arch(t*L);
        const beltY=belt(t);
        lower.push([side(t,base,s,-.01),side(t,base+.055,s,.008)]);
        panels.push([side(t,base+.055,s,.008),side(t,lerp(base+.055,beltY,.65),s,.018),
                     side(t,beltY-.026,s,.018)]);
        shoulder.push([side(t,beltY-.026,s,.018),top(t,s)]);
        deck.push([top(t,s),top(t,.65*s),top(t,0)]);
      }
      grid(lower,tread);grid(panels,d.paint,1);grid(shoulder,d.paint,1);grid(deck,d.paint,1);
      const sill=side(0,.258,s,.022);
      tube([axles[0]+R+.11,sill[1],sill[2]],[axles[1]-R-.11,sill[1],sill[2]],.013,silver);
    }
    for(const t of [-1,1]) {
      const width=breadth(t),b=belt(t),x=t*L;
      const facePoint=(z,y,off=0)=>[x+t*off,y,z*width];
      for(let i=0;i<12;i++){
        const z=-1+i/6, next=z+1/6;
        quad(facePoint(z,.25),facePoint(next,.25),facePoint(next,.39),facePoint(z,.39),trim);
        quad(facePoint(z,.39),facePoint(next,.39),top(t,next),top(t,z),d.paint,1);
      }
      const trimPanel=(widthY,y0,y1,color,off)=>
        quad(facePoint(-widthY,y0,off),facePoint(widthY,y0,off),facePoint(widthY*.91,y1,off),
             facePoint(-widthY*.91,y1,off),color);
      trimPanel(.64,.285,.47,tread,.022);
      if(t<0) {
        for(const y of [.31,.351,.392]) tube(facePoint(-.58,y,.026),facePoint(.58,y,.026),.008,trim);
      }
      trimPanel(.216,.42,.535,silver,.03);
      trimPanel(.169,.454,.476,trim,.033);
      for(const s of [-1,1]){
        const lamp=t<0?white:rearLamp;
        const wing=[facePoint(s*.02,b-.16,.035),facePoint(s*.27,b-.048,.034),
                    facePoint(s*.77,b-.025,.043),facePoint(s*.93,b,.03)];
        for(let i=1;i<wing.length;i++) {
          tube(wing[i-1],wing[i],t<0?.029:.034,tread);
          const lifted=p=>[p[0]+t*.02,p[1]+.007,p[2]];
          tube(lifted(wing[i-1]),lifted(wing[i]),t<0?.014:.018,lamp);
        }
        if(t<0){
          const housing=[facePoint(s*.68,.49,.029),facePoint(s*.88,.5,.029),
                         facePoint(s*.90,b-.12,.029),facePoint(s*.71,b-.14,.029)];
          quad(...housing,trim);
          tube(facePoint(s*.74,b-.165,.035),facePoint(s*.855,b-.151,.035),.017,white);
        }
      }
    }

    // Each side has window glass bounded by painted A/C pillars and the B pillar.
    const cabinSide=(u,v,s)=>{
      const lowT=lerp(d.hood,d.tail,u),highT=lerp(d.roofFront,d.roofBack,u);
      const roofY=H*(.974+.018*Math.sin(Math.PI*u));
      return [L*lerp(lowT,highT,v),lerp(belt(lowT)+.023,roofY,v),
              s*W*lerp(.91-.045*Math.pow(2*u-1,2),.70-.032*Math.pow(2*u-1,2),v)];
    };
    for(const s of [-1,1]) {
      for(let i=0;i<40;i++){
        const a=i/40,b=(i+1)/40;
        for(const [v0,v1,part] of [[0,.07,"seal"],[.07,.93,"glass"],[.93,1,"frame"]]){
          const pillar=a<.04||a>=.92, mullion=(a>=.46&&a<.5)||(a>=.78&&a<.80);
          const color=pillar?d.paint:part==="frame"||part==="seal"?trim:mullion?tread:glass;
          quad(cabinSide(a,v0,s),cabinSide(b,v0,s),cabinSide(b,v1,s),cabinSide(a,v1,s),
               color,part==="glass"&&!mullion&&!pillar?2:0);
        }
      }
      const m=cabinSide(.14,.17,s);
      tube(m,[m[0]-.054,m[1]+.012,m[2]+s*.115],.026,trim);
      ellipsoid([m[0]-.07,m[1]+.038,m[2]+s*.155],[.098,.052,.073],d.paint);
      for(const t of [-.07,.45]){
        const p=side(t,belt(t)-.09,s,.025);
        tube(p,[p[0]+.11,p[1]+.004,p[2]],.014,hub);
      }
      const seam=cabinSide(.48,0,s)[0]/L;
      tube(side(seam,belt(seam)-.07,s,.021),side(seam-.015,.33,s,.021),.005,shade(d.paint,.58));
    }
    // Windshield, rear glass and roof share edge vertices with the side panels.
    const across=(u,v,z)=>{
      const p=cabinSide(u,v,1);
      return [p[0],p[1]+.022*(1-z*z),p[2]*z];
    };
    for(const u of [0,1]){
      for(let i=0;i<18;i++){
        const z0=-1+i/9,z1=z0+1/9;
        for(const [v0,v1] of [[0,.07],[.07,.95],[.95,1]]){
          const color=i===0||i===17?d.paint:v0===.07?glass:trim;
          quad(across(u,v0,z0),across(u,v0,z1),across(u,v1,z1),across(u,v1,z0),
               color,color===glass?2:1);
        }
      }
    }
    for(let i=0;i<16;i++){
      for(let j=0;j<12;j++){
        const z0=-1+j/6,z1=z0+1/6,a=i/16,b=(i+1)/16;
        quad(across(a,1,z0),across(a,1,z1),across(b,1,z1),across(b,1,z0),d.darkRoof?trim:d.paint,1);
      }
    }
    if(d.l>4.7){
      for(const s of [-1,1]){
        const rail=u=>{const p=across(u,1,.84*s);p[1]+=.038;return p};
        tube(rail(.04),rail(.92),.016,silver);
      }
    }

    for(const x of axles) for(const s of [-1,1]){
      const z=W-.088;
      const wheelPoint=(r,angle,depth)=>[x+r*Math.cos(angle),R+r*Math.sin(angle),s*(z+depth)];
      const circle=(r,depth)=>Array.from({length:41},(_,i)=>wheelPoint(r,tau*i/40,depth));
      for(const [r1,z1,r2,z2,c] of [[R*.87,-.104,R,-.075,rubber],[R,-.075,R,.074,tread],
          [R,.074,R*.91,.107,rubber],[R*.91,.107,R*.70,.109,tread],
          [R*.70,.109,R*.65,.115,silver],[R*.65,.115,0,.115,trim]]){
        grid([circle(r1,z1),circle(r2,z2)],c);
      }
      for(let j=0;j<d.spokes;j++){
        const a=tau*j/d.spokes;
        for(const delta of [-.08,.10]){
          const angle=a+delta;
          quad(wheelPoint(.078,angle-.23,.121),wheelPoint(R*.64,angle+.02,.121),
               wheelPoint(R*.62,angle+.17,.121),wheelPoint(.066,angle+.18,.121),silver,1);
        }
      }
      grid([circle(.066,.124),circle(0,.124)],hub);
    }
    return faces;
  }

  // Resolve intersecting panels, rims and light strips per pixel. Rendering is
  // demand-driven and keeps working on machines with hardware 3D disabled.
  function draw(canvas,mesh,yaw,pitch) {
    const width=canvas.clientWidth,height=canvas.clientHeight;
    if(!width||!height) return;
    const density=Math.min(1.75,Math.max(1.25,window.devicePixelRatio||1));
    const w=Math.round(width*density),h=Math.round(height*density);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    const context=canvas.getContext("2d");
    if(!context)return;
    const pixels=context.createImageData(w,h),depth=new Float32Array(w*h);
    const right=[Math.cos(yaw),0,-Math.sin(yaw)];
    const eye=[Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)];
    const up=cross(eye,right),light=unit([-.46,.88,.36]),half=unit(eye.map((v,i)=>v+light[i]));
    const scale=Math.min(w/5.55,h/2.95),cameraDistance=10;
    const project=point=>{
      const p=[point[0],point[1]-.79,point[2]],inv=1/(cameraDistance-dot(p,eye));
      return [w*.50+dot(p,right)*inv*cameraDistance*scale,
              h*.49-dot(p,up)*inv*cameraDistance*scale,inv];
    };
    for(const face of mesh){
      let n=face.normal;
      if(dot(n,eye)<0)n=n.map(x=>-x);
      const diffuse=.63+.31*Math.max(0,dot(n,light))+.07*Math.max(0,n[1]);
      const spec=Math.pow(Math.max(0,dot(n,half)),face.finish===2?19:25);
      // A broad studio softbox creates a legible highlight across the glazing.
      const reflectedY=2*dot(n,eye)*n[1]-eye[1];
      const softbox=Math.exp(-((reflectedY-.48)**2)/.035);
      const shine=face.finish===2?softbox*53+spec*67:face.finish===1?softbox*19+spec*54:spec*7;
      const rgb=face.color.map((v,i)=>Math.round(Math.min(255,v*diffuse+shine+(face.finish===2?i*3:0))));
      const [a,b,c]=face.points.map(project);
      const area=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]);
      if(Math.abs(area)<.01)continue;
      const xmin=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0]))), xmax=Math.min(w-1,Math.ceil(Math.max(a[0],b[0],c[0])));
      const ymin=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1]))), ymax=Math.min(h-1,Math.ceil(Math.max(a[1],b[1],c[1])));
      const dx1=(c[1]-a[1])/area,dy1=(a[0]-c[0])/area;
      const dx2=(a[1]-b[1])/area,dy2=(b[0]-a[0])/area;
      for(let y=ymin;y<=ymax;y++){
        let beta=(xmin+.5-a[0])*dx1+(y+.5-a[1])*dy1;
        let gamma=(xmin+.5-a[0])*dx2+(y+.5-a[1])*dy2;
        for(let x=xmin;x<=xmax;x++,beta+=dx1,gamma+=dx2){
          if(beta<0||gamma<0||beta+gamma>1)continue;
          const z=a[2]+beta*(b[2]-a[2])+gamma*(c[2]-a[2]),k=y*w+x;
          if(z<=depth[k])continue;
          depth[k]=z;
          const p=k*4;
          pixels.data[p]=rgb[0];pixels.data[p+1]=rgb[1];pixels.data[p+2]=rgb[2];pixels.data[p+3]=255;
        }
      }
    }
    context.putImageData(pixels,0,0);
  }

  let selectedId="vf6", teardown=()=>{};
  function init(vehicles) {
    const host=document.getElementById("vehicle-garage");
    if(!host)return;
    teardown();
    const valid=vehicles.filter(v=>Object.hasOwn(designs,v.id));
    if(!valid.length){host.replaceChildren();return}
    if(!valid.some(v=>v.id===selectedId))selectedId=valid[0].id;
    host.innerHTML=`<div class="vg-field"><label for="vg-model">Mẫu xe</label><select id="vg-model"></select></div>
      <div class="vg-stage"><div class="vg-shadow" aria-hidden="true"></div>
      <canvas class="vg-canvas" tabindex="0" role="img" aria-describedby="vg-hint"></canvas>
      <span class="vg-orbit" aria-hidden="true">360°</span></div>
      <div id="vg-hint" class="vg-caption">Minh họa 3D · Kéo hoặc dùng phím mũi tên để xoay.</div>
      <div class="vg-spec" aria-live="polite"></div>`;
    const select=host.querySelector("select"),canvas=host.querySelector("canvas"),spec=host.querySelector(".vg-spec");
    for(const v of valid)select.add(new Option(v.name,v.id));
    select.value=selectedId;
    let mesh,yaw,pitch,frame=0,drag=null;
    const render=()=>{
      if(!frame) frame=requestAnimationFrame(()=>{frame=0;draw(canvas,mesh,yaw,pitch)});
    };
    const setVehicle=()=>{
      selectedId=select.value;
      const v=valid.find(item=>item.id===selectedId);
      mesh=buildMesh(designs[v.id]);yaw=-.62;pitch=.245;
      const number=n=>new Intl.NumberFormat("vi-VN",{maximumFractionDigits:2}).format(n);
      spec.textContent=`Pin khả dụng ${number(v.battery_kwh)} kWh · Sạc nhanh trung bình 10–70% ≈ ${number(v.charging_kw)} kW.`;
      const rates=document.createElement("div");
      rates.textContent=`Mô phỏng đường thường ${number(v.consumption_kwh_100km)} · cao tốc ${number(v.highway_kwh_100km)} kWh/100 km.`;
      spec.append(rates);
      canvas.setAttribute("aria-label",`Minh họa xe ${v.name} có thể xoay`);
      render();
    };
    const rotate=(horizontal,vertical=0)=>{
      yaw=(yaw+horizontal)%tau;pitch=Math.min(.54,Math.max(.05,pitch+vertical));render();
    };
    select.addEventListener("change",()=>{
      setVehicle();host.dispatchEvent(new CustomEvent("vehiclechange",{bubbles:true,detail:{id:selectedId}}));
    });
    canvas.addEventListener("keydown",event=>{
      const motion={ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,.045],ArrowDown:[0,-.045]};
      if(Object.hasOwn(motion,event.key)){event.preventDefault();rotate(...motion[event.key])}
    });
    canvas.addEventListener("pointerdown",e=>{
      if(!e.isPrimary||e.button!==0)return;
      drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove",e=>{
      if(!drag||!e.isPrimary)return;
      rotate((e.clientX-drag[0])*.011,(drag[1]-e.clientY)*.006);drag=[e.clientX,e.clientY];
    });
    canvas.addEventListener("lostpointercapture",()=>{drag=null});
    const observer=new ResizeObserver(render);
    setVehicle();observer.observe(canvas);
    teardown=()=>{observer.disconnect();cancelAnimationFrame(frame)};
  }
  window.vehicleGarage={init,selected:()=>selectedId, restore(id) {
    const select=document.getElementById("vg-model");
    if(select && Object.hasOwn(designs,id) && select.value!==id) {
      select.value=id;
      select.dispatchEvent(new Event("change"));
    }
  }};
})();
