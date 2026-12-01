(() => {
  "use strict";

  // The axles, dimensions and profiles are in metres. The nose is at negative X.
  const designs = {
    vf5: {
      size: [3.965, 1.720, 1.580], wheelbase: 2.513, radius: .329, axleOffset: -.055,
      paint: [224, 91, 29], roof: [38, 41, 46], skirt: .36, taper: .23, rearTaper: .15,
      shoulder: [[-1,.83],[-.88,.91],[-.62,.99],[-.40,1.03],[0,1.04],[.53,1.12],[.82,1.12],[1,1.03]],
      greenhouse: [-.48,-.14,.62,.87], glassSlope: .045, rim: 5, rimSweep: .19,
      front: {wing: [[.04,.81],[.20,.85],[.42,.89],[.78,.95]], lamp: [[.67,.50],[.91,.55],[.90,.77],[.69,.73]], blades: 1},
      rear: {wing: [[.025,.82],[.28,.86],[.63,.91],[.94,.93]], wide: true},
    },
    vf6: {
      size: [4.238, 1.820, 1.594], wheelbase: 2.730, radius: .350, axleOffset: -.04,
      paint: [87, 132, 112], roof: [87, 132, 112], skirt: .30, taper: .27, rearTaper: .18,
      shoulder: [[-1,.80],[-.87,.89],[-.60,.97],[-.37,1.05],[0,1.07],[.53,1.12],[.82,1.10],[1,.995]],
      greenhouse: [-.50,-.12,.51,.84], glassSlope: .09, rim: 5, rimSweep: .33,
      front: {wing: [[.036,.77],[.22,.86],[.48,.90],[.83,.97]], lamp: [[.68,.51],[.91,.57],[.91,.80],[.73,.76]], blades: 3},
      rear: {wing: [[.025,.80],[.24,.89],[.58,.92],[.94,.95]], wide: false},
    },
    vf8: {
      size: [4.750, 1.934, 1.667], wheelbase: 2.950, radius: .362, axleOffset: .035,
      paint: [159, 32, 46], roof: [159, 32, 46], skirt: .29, taper: .24, rearTaper: .16,
      shoulder: [[-1,.89],[-.88,.94],[-.63,1.03],[-.40,1.10],[0,1.10],[.56,1.15],[.82,1.12],[1,1.04]],
      greenhouse: [-.43,-.08,.50,.85], glassSlope: .06, rim: 6, rimSweep: .09,
      front: {wing: [[.034,.77],[.20,.86],[.43,.91],[.88,.94]], lamp: [[.53,.48],[.90,.54],[.93,.82],[.61,.76]], blades: 2},
      rear: {wing: [[.025,.77],[.23,.85],[.55,.89],[.93,.93]], wide: true},
    },
  };

  const finish = {matte: 0, paint: 1, glass: 2, metal: 3, lamp: 4};
  const color = {
    tire: [32, 33, 36], tread: [23, 24, 27], trim: [40, 43, 47], intake: [15, 18, 21],
    glass: [36, 47, 56], chrome: [187, 195, 199], alloy: [101, 109, 119],
    disc: [77, 82, 87], led: [210, 234, 247], red: [218, 31, 51], lens: [76, 15, 22],
  };
  const tau = Math.PI * 2;
  const lerp = (a,b,t) => a+(b-a)*t;
  const sub = (a,b) => a.map((v,i)=>v-b[i]);
  const dot = (a,b) => a.reduce((sum,v,i)=>sum+v*b[i],0);
  const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const unit = a => {const length=Math.hypot(...a)||1;return a.map(v=>v/length)};
  const shade = (c,k) => c.map(v=>v*k);
  const samples = (steps,fn) => Array.from({length:steps+1},(_,i)=>fn(i/steps));

  function profile(knots, t) {
    const i = knots.findIndex(([x])=>x>=t);
    if (i<=0) return knots[i<0?knots.length-1:0][1];
    const [a,ya]=knots[i-1], [b,yb]=knots[i];
    const [lo,yl]=knots[Math.max(i-2,0)], [hi,yh]=knots[Math.min(i+1,knots.length-1)];
    const u=(t-a)/(b-a);
    const m0=(yb-yl)/(b-lo)*(b-a), m1=(yh-ya)/(hi-a)*(b-a);
    return lerp(ya,yb,u*u*(3-2*u)) + u*(1-u)*((1-u)*m0-u*m1);
  }

  function buildMesh(d) {
    const faces=[];
    function triangle(a,b,c,rgb,material=finish.matte,normal) {
      faces.push({points:[a,b,c], color:rgb, finish:material, normal:normal||unit(cross(sub(b,a),sub(c,a)))});
    }
    function quad(a,b,c,e,rgb,material,normal) {
      triangle(a,b,c,rgb,material,normal);
      triangle(a,c,e,rgb,material,normal);
    }
    function grid(rows,rgb,material) {
      for(let i=1;i<rows.length;i++){
        for(let j=1;j<rows[i].length;j++){
          const a=rows[i-1][j-1], b=rows[i][j-1], c=rows[i][j], e=rows[i-1][j];
          quad(a,b,c,e,rgb,material,unit(cross(sub(c,a),sub(e,b))));
        }
      }
    }
    function patch(surface,rgb,material,rows=18,cols=12) {
      grid(samples(rows,u=>samples(cols,v=>surface(u,v))),rgb,material);
    }
    function ribbon(points,thickness,rgb,material,across=[0,1,0]) {
      const edge=(p,side)=>p.map((x,i)=>x+across[i]*thickness*side/2);
      grid(points.map(p=>[edge(p,-1),edge(p,1)]),rgb,material);
    }
    function ellipsoid(center,radii,rgb,material) {
      patch((u,v)=>{
        const lat=Math.PI*(u-.5),theta=tau*v;
        return [center[0]+radii[0]*Math.cos(lat)*Math.cos(theta), center[1]+radii[1]*Math.sin(lat),
                center[2]+radii[2]*Math.cos(lat)*Math.sin(theta)];
      },rgb,material,14,28);
    }

    const [length,width,height]=d.size, L=length/2, W=width/2, R=d.radius;
    const axles=[d.axleOffset-d.wheelbase/2,d.axleOffset+d.wheelbase/2];
    const cavity=R+.045, sill=.195;
    const arch=x=>{
      const dx=Math.min(...axles.map(axle=>Math.abs(x-axle)));
      return dx<cavity ? Math.max(sill,R+Math.sqrt(cavity*cavity-dx*dx)) : sill;
    };
    // Sample the wheel openings at their edges so the sill doesn't cut across a tyre.
    const sections=samples(110,u=>lerp(-1,1,u));
    for(const x of axles) {
      const edge=Math.sqrt(cavity*cavity-(R-sill)**2);
      for(const side of [-1,1]) {
        sections.push((x+side*edge)/L);
        sections.push((x+side*(cavity-.001))/L);
        sections.push((x+side*(cavity+.001))/L);
      }
    }
    sections.sort((a,b)=>a-b);
    const shoulder=t=>profile(d.shoulder,t);
    const breadth=t=>W*(1-d.taper*Math.max(0,-t)**7-d.rearTaper*Math.max(0,t)**8);
    function sidePoint(t,y,s,offset=0) {
      const z=breadth(t);
      const f=Math.max(0,y-sill)/(shoulder(t)-sill);
      const wheelBulge=.033*Math.exp(-Math.min(...axles.map(x=>(t*L-x)**2))/.24);
      const sillInset= .076*Math.max(0,1-f/.30)**1.4;
      const upperInset=.079*Math.max(0,(f-.68)/.32)**1.5;
      const doorShape=.034*Math.exp(-((f-.40)**2)/.026)*Math.max(0,1-t*t);
      const bumperSweep=(t<0?.11:.075)*Math.max(0,1-f)**2.2*Math.abs(t)**9;
      return [t*L-t*bumperSweep,y,s*(z+wheelBulge-sillInset-upperInset-doorShape+offset)];
    }
    function deck(t,z) {
      const [x,y,edge]=sidePoint(t,shoulder(t),1);
      const crown=(.084-.047*Math.abs(t)**6)*(1-z*z);
      return [x,y+crown,edge*z];
    }
    const alongDeck=(t,z,offset=.003)=>{
      const p=deck(t,z);
      p[1]+=offset;
      return p;
    };
    for(const s of [-1,1]) {
      const lower=(t,v)=>sidePoint(t,arch(t*L)+v,s);
      const archBand=t=>.033+(d.skirt-sill)*Math.exp(-((arch(t*L)-sill)**2)/.019);
      grid(sections.map(t=>samples(7,v=>lower(t,v*archBand(t)))),color.trim);
      grid(sections.map(t=>samples(21,v=>sidePoint(t,lerp(arch(t*L)+archBand(t),shoulder(t),v),s))),d.paint,finish.paint);
      grid(sections.map(t=>samples(20,v=>deck(t,v*s))),d.paint,finish.paint);
      for(const axle of axles) {
        const arc=samples(60,u=>{
          const x=lerp(axle-cavity+.0001,axle+cavity-.0001,u);
          return sidePoint(x/L,arch(x)-.001,s);
        });
        grid(arc.map(([x,y,z])=>[[x,y,z],[x,y,s*(W-.285)]]),color.intake);
        grid(arc.map(([x,y])=>[[x,y,s*(W-.285)],[x,sill,s*(W-.285)]]),color.intake);
      }
      const line=(t,y)=>sidePoint(t,y,s,.0035);
      const doorY=t=>shoulder(t)-.146;
      const first=d.greenhouse[0]+.04;
      for(const [a,b] of [[first, -.01],[.005,.41]]) {
        const bottom=d.skirt+.015;
        const bottomT=t=>Math.max(t,(axles[0]+cavity+.015)/L);
        const seam=(t,end)=>samples(18,u=>{
          const y=lerp(doorY(t)+.085,bottom,u);
          return line(lerp(t,bottomT(t)+end,u*u),y);
        });
        ribbon(seam(a,.028),.005,shade(d.paint,.43),finish.matte,[1,0,0]);
        ribbon(seam(b,-.017),.005,shade(d.paint,.43),finish.matte,[1,0,0]);
        ribbon(samples(18,u=>line(lerp(bottomT(a)+.027,b-.017,u),bottom)),.005,shade(d.paint,.43));
        const handle=line(b-.056,doorY(b));
        ellipsoid(handle,[.078,.011,.009],d.roof===d.paint?d.paint:color.trim,finish.paint);
      }
      const rocker=samples(30,u=>line(lerp(-.44,.46,u),.244));
      ribbon(rocker,.014,shade(color.alloy,d.skirt>.33?.65:1),finish.metal);
      if(d.front.blades===2) {
        const t=(axles[0]+R+.033)/L;
        patch((u,v)=>line(t+.065*u+.009*v,lerp(.66,.694,v)),color.trim,finish.paint,8,3);
      }
      const hood=samples(35,u=>{
        const t=lerp(-.984,d.greenhouse[0]-.044,u);
        return alongDeck(t,s*lerp(.79,.69,u));
      });
      ribbon(hood,.004,shade(d.paint,.59),finish.matte,[0,0,1]);
    }

    // The bumper and its details use the same curved surface. All overlays sit above it.
    for(const t of [-1,1]) {
      const front=t===-1, bottom=sill+.005;
      function face(z,v,offset=0) {
        const [x,y,edge]=sidePoint(t,lerp(bottom,shoulder(t),v),1);
        const bulge=(front?.125:.085)*(1-z*z)*(1-.33*v);
        return [x+t*(bulge+offset-(front?.084:.057)),y+.033*v**4*(1-z*z),edge*z];
      }
      // Blend the upper edge into the bonnet and tailgate.
      const endDeck=z=>deck(t,z);
      patch((u,v)=> {
        const z=2*u-1;
        const end=face(z,1);
        return end.map((k,i)=>lerp(k,endDeck(z)[i],v));
      },d.paint,finish.paint,40,6);
      patch((u,v)=>face(2*u-1,lerp(.24,1,v)),d.paint,finish.paint,44,30);
      patch((u,v)=>face(2*u-1,.24*v),color.trim,finish.matte,44,12);
      for(const s of [-1,1]){
        for(const [min,max,rgb,material] of [[0,.24,color.trim,finish.matte],[.24,1,d.paint,finish.paint]]) {
          patch((u,v)=>{
            const level=lerp(min,max,u);
            const panel=face(s,level);
            const body=sidePoint(t,lerp(bottom,shoulder(t),level),s);
            return panel.map((p,i)=>lerp(p,body[i],v));
          },rgb,material,18,4);
        }
      }
      const panel=(corners,rgb,material,off=.005)=>{
        const [a,b,c,e]=corners;
        patch((u,v)=>face(lerp(lerp(a[0],b[0],u),lerp(e[0],c[0],u),v),
                            lerp(lerp(a[1],b[1],u),lerp(e[1],c[1],u),v),off),
              rgb,material,15,9);
      };
      if(front) {
        panel([[-.51,.15],[.51,.15],[.60,.36],[-.60,.36]],color.intake,finish.matte);
        for(let i=0;i<5;i++){
          const v=.174+i*.035;
          ribbon(samples(27,u=>face(lerp(-.49,.49,u),v,.007)),.0055,color.trim);
        }
        ribbon(samples(35,u=>face(lerp(-.69,.69,u),.118+.026*(2*u-1)**2,.009)),.012,color.alloy,finish.metal);
      } else {
        panel([[-.53,.12],[.53,.12],[.74,.28],[-.74,.28]],color.intake,finish.matte);
        ribbon(samples(35,u=>face(lerp(-.52,.52,u),.133,.008)),.014,color.alloy,finish.metal);
      }

      const lightSpec=front?d.front:d.rear;
      for(const s of [-1,1]){
        const sidePanel=(corners,rgb,material,off)=>panel(corners.map(([z,v])=>[z*s,v]),rgb,material,off);
        if(front){
          sidePanel(lightSpec.lamp,color.intake,finish.glass,.012);
          const [,,tip,inner]=lightSpec.lamp;
          sidePanel([[inner[0]+.017,inner[1]-.033],[tip[0]-.011,tip[1]-.024],tip,inner],
                    color.alloy,finish.metal,.017);
          const [a,b,c,e]=lightSpec.lamp;
          for(let i=0;i<lightSpec.blades;i++) {
            const pos=(i+1)/(lightSpec.blades+1);
            const z=lerp(a[0]+.018,b[0]-.013,pos);
            const y=lerp(a[1],b[1],pos)+.051;
            ellipsoid(face(s*z,y+.025,.018),[.016,.035,.032],color.alloy,finish.metal);
            ellipsoid(face(s*z,y+.025,.035),[.010,.018,.018],color.led,finish.lamp);
          }
          sidePanel([[.65,.18],[.92,.19],[.91,.41],[.75,.35]],color.trim,finish.matte,.006);
        } else {
          sidePanel([[.68,.25],[.88,.27],[.87,.32],[.69,.31]],color.lens,finish.glass,.008);
          ribbon(samples(12,u=>face(s*lerp(.725,.87,u),lerp(.284,.297,u),.011)),.012,color.red,finish.lamp);
        }
        const points=samples(30,u=>{
          const z=lerp(lightSpec.wing[0][0],lightSpec.wing.at(-1)[0],u);
          return face(s*z,profile(lightSpec.wing,z),.011);
        });
        ribbon(points,front?.044:.050,front?color.intake:color.lens,finish.glass);
        const lit=points.map(([x,y,z])=>[x+t*.004,y,z]);
        ribbon(lit,front?.014:lightSpec.wide?.018:.013,front?color.led:color.red,finish.lamp);
        const wrap=samples(18,u=>{
          const distance=front?.12:.082;
          const end=lightSpec.wing.at(-1)[1];
          const at=t*(1-distance*u);
          const y=lerp(bottom,shoulder(at),lerp(end-.012,.965,u));
          return sidePoint(at,y,s,.004);
        });
        ribbon(wrap,.028,front?color.trim:color.lens,finish.glass);
        ribbon(wrap.map(([x,y,z])=>[x,y,z+s*.002]),.009,front?color.led:color.red,finish.lamp);
        const badge=samples(8,u=>face(s*lerp(.003,.065,u),lerp(.751,.826,u),.026));
        ribbon(badge,.020,color.chrome,finish.metal);
      }
      const plateY=front?.49:.53;
      panel([[-.235,plateY-.058],[.235,plateY-.058],[.235,plateY+.056],[-.235,plateY+.056]],color.trim,finish.matte,.014);
      panel([[-.205,plateY-.043],[.205,plateY-.043],[.205,plateY+.041],[-.205,plateY+.041]],shade(color.chrome,.91),finish.metal,.019);
    }

    const [frontBase,roofStart,roofEnd,rearBase]=d.greenhouse;
    function cabin(u,v,z) {
      const foot=lerp(frontBase,rearBase,u), roof=lerp(roofStart,roofEnd,u);
      const dz=1-z*z;
      const [,,edge]=deck(foot,1);
      const roofWidth=W*(.72-.095*Math.abs(2*u-1)**3-d.glassSlope*Math.max(0,u-.50));
      const roofHeight=height-.075+d.glassSlope*(.32-u)+.050*Math.sin(Math.PI*u)+.037*dz;
      const lowY=deck(foot,.99*z)[1]+.008;
      const glassBow=(.036*u**5-.055*(1-u)**5)*dz*Math.sin(v*Math.PI);
      return [lerp(foot,roof,v)*L+glassBow,lerp(lowY,roofHeight,v),lerp(edge*.99,roofWidth,v)*z];
    }
    for(const s of [-1,1]) {
      const panels=[[0,.035,d.paint,finish.paint],[.035,.402,color.glass,finish.glass],
        [.402,.44,color.intake,finish.paint],[.44,.75,color.glass,finish.glass],
        [.75,.777,color.intake,finish.paint],[.777,.924,color.glass,finish.glass],[.924,1,d.roof,finish.paint]];
      for(const [a,b,rgb,material] of panels) {
        patch((u,v)=>cabin(lerp(a,b,u),lerp(.125,.915,v),s),rgb,material,Math.max(2,Math.ceil(50*(b-a))),12);
      }
      patch((u,v)=>cabin(u,v*.125,s),d.paint,finish.paint,48,5);
      patch((u,v)=>cabin(u,lerp(.915,1,v),s),d.roof,finish.paint,48,5);
      const brightBelt=samples(43,u=>{
        const p=cabin(lerp(.034,.924,u),.125,s);p[2]+=s*.004;return p;
      });
      ribbon(brightBelt,.009,d.skirt>.33?color.trim:color.chrome,finish.metal);
      const mirror=cabin(.12,.115,s);
      ellipsoid([mirror[0],mirror[1]+.017,mirror[2]+s*.050],[.060,.025,.093],color.trim,finish.paint);
      ellipsoid([mirror[0]-.013,mirror[1]+.066,mirror[2]+s*.163],[.103,.055,.084],d.roof,finish.paint);
      ellipsoid([mirror[0]+.054,mirror[1]+.065,mirror[2]+s*.163],[.039,.036,.067],color.glass,finish.glass);
    }
    for(const end of [0,1]){
      patch((u,v)=>cabin(end,v,2*u-1),d.roof,finish.paint,34,20);
      patch((u,v)=>{
        const p=cabin(end,lerp(.085,.946,v),(2*u-1)*lerp(.945,.914,v));
        p[0]+=(end?1:-1)*.004;
        return p;
      },color.glass,finish.glass,36,24);
      if(end) {
        patch((u,v)=>{
          const p=cabin(1,1,(2*u-1)*.91);
          return [p[0]+.132*v,p[1]+.008-.030*v,p[2]];
        },d.roof,finish.paint,32,8);
      }
    }
    patch((u,v)=>cabin(u,1,2*v-1),d.roof,finish.paint,42,28);
    if(d.front.blades===2) {
      for(const s of [-1,1]){
        patch((u,v)=>{
          const p=cabin(lerp(.10,.90,u),1,s*(.83+v*.048));
          p[1]+=.037*Math.sin(Math.PI*u)**.55;
          return p;
        },color.chrome,finish.metal,25,3);
      }
    }

    for(const x of axles) for(const s of [-1,1]){
      const track=W-.12;
      const circle=(r,depth,angle)=>[x+r*Math.cos(angle),R+r*Math.sin(angle),s*(track+depth)];
      const ring=(r1,d1,r2,d2,rgb,material)=>{
        patch((u,v)=>circle(lerp(r1,r2,v),lerp(d1,d2,v),tau*u),rgb,material,64,3);
      };
      const rim=R*.738;
      ring(R*.80,-.118,R*.963,-.099,color.tire);
      ring(R*.963,-.099,R,-.077,color.tire);
      ring(R,-.077,R,.070,color.tread);
      ring(R,.070,R*.977,.094,color.tire);
      ring(R*.977,.094,R*.925,.108,color.tire);
      ring(R*.925,.108,rim,.114,color.tire);
      ring(rim,.114,rim*.954,.116,color.chrome,finish.metal);
      ring(rim*.954,.116,rim*.91,.082,color.alloy,finish.metal);
      ring(rim*.91,.082,0,.044,color.intake);
      ring(rim*.82,.052,0,.052,color.disc,finish.metal);
      ring(rim*.81,.053,rim*.765,.053,color.alloy,finish.metal);
      ellipsoid(circle(rim*.70,.056,2.63),[.036,.057,.01],color.trim,finish.paint);
      for(let i=0;i<d.rim;i++){
        const theta=tau*i/d.rim;
        for(const split of [-1,1]) {
          patch((u,v)=>{
            const a=theta+d.rimSweep*u+(v-.5)*lerp(.47,.12,u)+split*.126*u;
            return circle(lerp(rim*.23,rim*.94,u),lerp(.130,.113,u),a);
          },split<0?color.chrome:color.alloy,finish.metal,9,4);
        }
      }
      ring(rim*.25,.133,0,.141,color.alloy,finish.metal);
      ring(rim*.10,.143,0,.143,color.intake,finish.paint);
      for(let i=0;i<5;i++) {
        ellipsoid(circle(rim*.155,.143,i*tau/5),[.009,.009,.004],color.chrome,finish.metal);
      }
      for(let i=0;i<56;i++) {
        const a=i*tau/56;
        quad(circle(R*.996,.061,a),circle(R*.996,.061,a+.014),circle(R*1.0002,-.059,a+.044),
             circle(R*1.0002,-.059,a+.030),color.tire);
      }
    }
    return faces;
  }

  // Resolve intersecting panels, rims and light strips per pixel. Rendering is
  // demand-driven and keeps working on machines with hardware 3D disabled.
  function draw(canvas,mesh,design,yaw,pitch) {
    const width=canvas.clientWidth,height=canvas.clientHeight;
    if(!width||!height) return;
    const density=Math.min(2,Math.max(1.65,window.devicePixelRatio||1));
    const w=Math.round(width*density),h=Math.round(height*density);
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    const context=canvas.getContext("2d");
    if(!context)return;
    const pixels=context.createImageData(w,h),depth=new Float32Array(w*h);
    const right=[Math.cos(yaw),0,-Math.sin(yaw)];
    const eye=[Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)];
    const up=cross(eye,right),light=unit([-.61,.71,.36]);
    const scale=Math.min(w/5.43,h/2.90),cameraDistance=9.2;
    const projection=new Map();
    const project=point=>{
      const cached=projection.get(point);
      if(cached) return cached;
      const p=[point[0],point[1]-.79,point[2]],inv=1/(cameraDistance-dot(p,eye));
      const screen=[w*.50+dot(p,right)*inv*cameraDistance*scale,
              h*.46-dot(p,up)*inv*cameraDistance*scale,inv];
      projection.set(point,screen);
      return screen;
    };
    for(const face of mesh){
      let n=face.normal;
      if(dot(n,eye)<0)n=n.map(x=>-x);
      const facing=dot(n,eye), reflection=n.map((v,i)=>2*facing*v-eye[i]);
      const key=Math.max(0,dot(n,light));
      const diffuse=.58+.25*key+.18*Math.max(0,n[1]);
      const sky=.5+.5*Math.tanh((reflection[1]-.01)*6);
      const softbox=Math.exp(-((reflection[1]-.37)**2)/.077)*(.40+.60*Math.abs(reflection[2]));
      const rim=Math.exp(-((reflection[1]-.10)**2)/.014)*Math.max(0,-reflection[2]);
      const grazing=(1-facing)**3;
      let base=diffuse+.11, shine=5*softbox+3*grazing;
      switch(face.finish) {
        case finish.paint:
          base=diffuse*.85+.23*sky;
          shine=23*softbox+10*rim+8*grazing;
          break;
        case finish.glass:
          base=diffuse*.74;
          shine=15*sky+30*softbox+9*rim+8*grazing;
          break;
        case finish.metal:
          base=.34+.46*sky+.24*key;
          shine=35*softbox+10*rim;
          break;
        case finish.lamp:
          base=.98;
          shine=7+6*softbox;
          break;
      }
      const [red,green,blue]=face.color;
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
          pixels.data[p]=red*base+.92*shine;
          pixels.data[p+1]=green*base+.96*shine;
          pixels.data[p+2]=blue*base+shine;
          pixels.data[p+3]=255;
        }
      }
    }
    context.putImageData(pixels,0,0);
    context.save();
    context.globalCompositeOperation="destination-over";
    const groundShadow=(x,z,a,b,opacity)=>{
      const p=project([x,0,z]), px=project([x+a,0,z]), pz=project([x,0,z+b]);
      context.setTransform(px[0]-p[0],px[1]-p[1],pz[0]-p[0],pz[1]-p[1],p[0],p[1]);
      const gradient=context.createRadialGradient(0,0,0,0,0,1);
      gradient.addColorStop(0,`rgba(26,31,40,${opacity})`);
      gradient.addColorStop(.65,`rgba(26,31,40,${opacity*.45})`);
      gradient.addColorStop(1,"rgba(26,31,40,0)");
      context.fillStyle=gradient;
      context.fillRect(-1,-1,2,2);
    };
    for(const axle of [-1,1]) for(const side of [-1,1]){
      groundShadow(design.axleOffset+axle*design.wheelbase/2,side*(design.size[1]/2-.12),.46,.33,.59);
    }
    groundShadow(.03,0,design.size[0]*.64,design.size[1]*.82,.40);
    context.restore();
  }

  const meshes=new Map();
  let selectedId="vf6", teardown=()=>{};
  function init(vehicles) {
    const host=document.getElementById("vehicle-garage");
    if(!host)return;
    teardown();
    const valid=vehicles.filter(v=>Object.hasOwn(designs,v.id));
    if(!valid.length){host.replaceChildren();return}
    if(!valid.some(v=>v.id===selectedId))selectedId=valid[0].id;
    host.innerHTML=`<div class="vg-field"><label for="vg-model">Mẫu xe</label><select id="vg-model"></select></div>
      <div class="vg-stage">
      <canvas class="vg-canvas" tabindex="0" role="img" aria-describedby="vg-hint"></canvas>
      <span class="vg-orbit" aria-hidden="true">360°</span></div>
      <div id="vg-hint" class="vg-caption">Minh họa 3D · Kéo hoặc dùng phím mũi tên để xoay.</div>
      <div class="vg-spec" aria-live="polite"></div>`;
    const select=host.querySelector("select"),canvas=host.querySelector("canvas"),spec=host.querySelector(".vg-spec");
    for(const v of valid)select.add(new Option(v.name,v.id));
    select.value=selectedId;
    let mesh,design,yaw,pitch,frame=0,drag=null;
    const render=()=>{
      if(!frame) frame=requestAnimationFrame(()=>{frame=0;draw(canvas,mesh,design,yaw,pitch)});
    };
    const setVehicle=()=>{
      selectedId=select.value;
      const v=valid.find(item=>item.id===selectedId);
      design=designs[v.id];
      if(!meshes.has(v.id))meshes.set(v.id,buildMesh(design));
      mesh=meshes.get(v.id);
      yaw=-.67;
      pitch=.30;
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
