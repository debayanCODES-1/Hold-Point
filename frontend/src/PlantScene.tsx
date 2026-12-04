import { useEffect, useRef, useState } from "react";
import "./plant-scene.css";

type V3 = [number, number, number];
type Color = [number, number, number];
type Vertex = { p: V3; n: V3; c: Color };
type Triangle = [Vertex, Vertex, Vertex];

const TAU = 2 * Math.PI;
const START_YAW = 0.56;
const START_PITCH = 0.49;
const difference = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a: V3, b: V3): V3 => [
  a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0],
];
const unit = (v: V3): V3 => {
  const length = Math.hypot(...v) || 1;
  return [v[0] / length, v[1] / length, v[2] / length];
};

function buildPlant() {
  const triangles: Triangle[] = [];
  const colors = new Map<string, Color>();
  function color(hex: string): Color {
    const existing = colors.get(hex);
    if (existing) return existing;
    const parsed: Color = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as Color;
    colors.set(hex, parsed);
    return parsed;
  }
  function face(points: V3[], hex: string, normals?: V3[]) {
    const normal = unit(cross(difference(points[1], points[0]), difference(points[2], points[0])));
    const vertices = points.map((p, i) => ({ p, n: normals?.[i] ?? normal, c: color(hex) }));
    for (let i = 1; i < vertices.length - 1; i++) triangles.push([vertices[0], vertices[i], vertices[i + 1]]);
  }
  function box(x: number, y: number, z: number, w: number, h: number, d: number, hex: string) {
    const l = x - w / 2, r = x + w / 2, b = y, t = y + h, f = z + d / 2, k = z - d / 2;
    face([[l,b,f],[r,b,f],[r,t,f],[l,t,f]], hex);
    face([[r,b,k],[l,b,k],[l,t,k],[r,t,k]], hex);
    face([[r,b,f],[r,b,k],[r,t,k],[r,t,f]], hex);
    face([[l,b,k],[l,b,f],[l,t,f],[l,t,k]], hex);
    face([[l,t,f],[r,t,f],[r,t,k],[l,t,k]], hex);
    face([[l,b,k],[r,b,k],[r,b,f],[l,b,f]], hex);
  }
  function tube(a: V3, b: V3, radius: number, hex: string, steps = 16) {
    const direction = unit(difference(b, a));
    const u = unit(cross(direction, Math.abs(direction[1]) < 0.85 ? [0,1,0] : [1,0,0]));
    const v = cross(direction, u);
    const at = (t: number): V3 => u.map((p,i) => p * Math.cos(t) + v[i] * Math.sin(t)) as V3;
    const offset = (p: V3, n: V3): V3 => p.map((coord,i) => coord + radius * n[i]) as V3;
    const end: V3[] = [], start: V3[] = [];
    for (let i = 0; i < steps; i++) {
      const n = at(TAU * i / steps), next = at(TAU * (i + 1) / steps);
      const p = offset(a,n), q = offset(b,n);
      face([p,offset(a,next),offset(b,next),q], hex, [n,next,next,n]);
      start.unshift(p); end.push(q);
    }
    face(end,hex);
    face(start,hex);
  }
  function hoop(x: number, y: number, z: number, radius: number, thickness: number, hex: string, segments = 40) {
    // Continuous horizontal annulus keeps even the narrowest grille rings legible.
    const ring = (r: number, t: number): V3 => [x+r*Math.cos(t), y, z+r*Math.sin(t)];
    for (let i = 0; i < segments; i++) {
      const a = i*TAU/segments, b = (i+1)*TAU/segments;
      face([ring(radius-thickness,a),ring(radius-thickness,b),ring(radius,b),ring(radius,a)],hex);
    }
  }
  const steel = "B4CDCA", edge = "698E8D", ink = "263D43", dark = "18343B";
  const panel = "598A87", teal = "52C7BE", lime = "D3EE70";

  // Concrete equipment plinth, recessed dark reveal and inset aisle markings.
  box(0,-0.55,0,13.05,0.27,7.75,"28454A");
  box(0,-0.28,0,13.2,0.24,7.9,"637A7B");
  box(0,-0.04,0,13.13,0.07,7.83,"9FB1AD");
  for (let x=-6; x<6.5; x+=1.65) box(x,0.031,0,0.018,0.008,7.76,"6C8281");
  for (let z=-3.6; z<3.9; z+=1.45) box(0,0.032,z,13.06,0.009,0.018,"728987");
  for (const z of [-3.48,3.48]) box(0,0.042,z,12.23,0.012,0.066,"EEE9BC");
  for (const x of [-6.11,6.11]) box(x,0.042,0,0.066,0.012,7.02,"EEE9BC");
  for (let x=-4.9; x<4.5; x+=0.6) box(x,0.045,2.86,0.36,0.012,0.075,"D3DFAC");
  box(-0.58,0.048,0.1,8.65,0.12,4.4,"788A83");

  // Chiller frame, isolators, removable coil banks and sheet-metal end caps.
  for (const x of [-4.3,-0.6,3.15]) for (const z of [-1.4,1.45]) {
    box(x,0.17,z,0.64,0.14,0.55,ink);
    tube([x,0.31,z],[x,0.55,z],0.19,lime);
  }
  box(-0.58,0.52,0.05,8.45,0.32,3.88,ink);
  box(-0.58,0.84,0.05,8.3,2.05,3.67,panel);
  for (const z of [-1.82,1.92]) {
    box(-0.58,0.93,z,8.14,1.82,0.12,dark);
    for (let x = -4.52; x < 3.47; x += 0.16) {
      box(x,1.0,z,0.045,1.66,0.19,"789F9C");
    }
    for (const y of [0.89,1.81,2.73]) box(-0.58,y,z,8.23,0.07,0.22,edge);
    for (const x of [-4.68,-2.02,0.75,3.49]) box(x,0.85,z,0.125,2.07,0.25,steel);
  }
  for (const x of [-4.71,3.55]) {
    box(x,0.83,0.05,0.09,2.08,3.76,steel);
    for (const z of [-1.62,-0.52,0.55,1.62]) box(x,0.96,z,0.12,1.86,0.035,edge);
  }
  box(-0.58,2.89,0.05,8.45,0.17,3.96,steel);
  for (const z of [-1.93,2.04]) box(-0.58,2.91,z,8.43,0.11,0.05,"D1DDD6");

  // Three turbine packs, each with swept blades, concentric guards and center cap.
  for (const x of [-3.26,-0.58,2.09]) {
    tube([x,3.06,0.05],[x,3.19,0.05],1.24,edge,48);
    tube([x,3.19,0.05],[x,3.212,0.05],1.17,"223B42",48);
    for (let blade=0; blade<7; blade++) {
      const a = blade*TAU/7;
      const p = (r: number,t: number,h: number): V3 => [x+r*Math.cos(a+t),h,0.05+r*Math.sin(a+t)];
      face([p(0.16,-0.1,3.247),p(0.85,0.05,3.25),p(1.07,0.35,3.232),p(0.75,0.58,3.27),p(0.2,0.32,3.27)],"79AAA5");
    }
    for (const r of [0.39,0.62,0.85,1.08,1.22]) hoop(x,3.298,0.05,r,0.032,steel);
    for (let spoke=0; spoke<6; spoke++) {
      const a = spoke*TAU/6;
      tube([x,3.33,0.05],[x+1.2*Math.cos(a),3.33,0.05+1.2*Math.sin(a)],0.024,edge,6);
    }
    tube([x,3.3,0.05],[x,3.40,0.05],0.19,steel,20);
    for (const z of [-1.6,1.7]) tube([x,3.06,z],[x,3.10,z],0.066,ink,8);
  }

  // External pump motors, manifold flanges and water pipes.
  for (const z of [-1.24,1.2]) {
    box(4.94,0.05,z,1.92,0.23,1.33,"859893");
    box(4.97,0.28,z,1.52,0.16,0.88,ink);
    tube([4.33,0.82,z],[5.65,0.82,z],0.4,"468F8F",24);
    for (let x=4.44; x<5.50; x+=0.13) tube([x,0.82,z],[x+0.045,0.82,z],0.43,teal,24);
    tube([5.65,0.82,z],[5.84,0.82,z],0.33,edge,20);
    box(5.02,1.17,z,0.47,0.23,0.43,lime);
    tube([4.27,0.82,z],[4.05,0.82,z],0.49,"346664",24);
    tube([3.59,1.39,z],[4.14,1.39,z],0.20,teal,24);
    tube([4.10,0.86,z],[4.10,1.40,z],0.20,teal,24);
    tube([3.77,1.39,z],[3.84,1.39,z],0.32,steel,24);
  }
  // Elevated service rack, color-coded pipes and valve wheels.
  for (const x of [-5.22,0.6,5.33]) {
    box(x,0.06,-2.84,0.5,0.10,0.59,ink);
    box(x,0.16,-2.84,0.17,2.0,0.22,edge);
    box(x,2.12,-2.73,0.21,0.14,1.05,steel);
  }
  for (const [z,y,r,c] of [[-2.59,2.45,0.21,"63CBC0"],[-3.05,2.39,0.13,steel]] as const) {
    tube([-5.67,y,z],[5.66,y,z],r,c,24);
    for (const x of [-5.23,-3.9,-1.4,0.6,3.2,5.33]) {
      tube([x-0.046,y,z],[x+0.046,y,z],r*1.18,steel,20);
    }
    tube([5.64,0.51,z],[5.64,y,z],r,c,20);
  }
  for (const x of [-4.52,3.75]) {
    tube([x,2.55,-2.59],[x,3.02,-2.59],0.065,steel,12);
    hoop(x,3.04,-2.59,0.30,0.075,lime,24);
    box(x,3.025,-2.59,0.55,0.035,0.048,lime);
  }
  // Electrical cabinet with inset display, keypad and conduit.
  box(-3.98,0.91,2.05,1.12,1.51,0.32,"C4D5C9");
  box(-3.98,2.32,2.06,1.19,0.11,0.38,lime);
  box(-4.03,1.80,2.224,0.62,0.36,0.03,ink);
  box(-4.03,1.88,2.247,0.44,0.18,0.02,"72C7B3");
  for (let i=0;i<3;i++) box(-4.2+i*0.20,1.49,2.24,0.085,0.085,0.026,i===0?lime:edge);
  tube([-4.25,0.24,2.05],[-4.25,0.91,2.05],0.067,edge,12);
  return triangles;
}

const plant = buildPlant();

function webGLRenderer(canvas: HTMLCanvasElement) {
  const gl = canvas.getContext("webgl", {alpha:true, antialias:true, premultipliedAlpha:false});
  if (!gl) return null;
  const program = gl.createProgram()!;
  const shaders: WebGLShader[] = [];
  function shader(type: number, src: string) {
    const instance = gl!.createShader(type)!;
    gl!.shaderSource(instance, src);
    gl!.compileShader(instance);
    if (!gl!.getShaderParameter(instance,gl!.COMPILE_STATUS)) throw new Error("Unable to compile plant material");
    gl!.attachShader(program,instance);
    shaders.push(instance);
  }
  shader(gl.VERTEX_SHADER,`
    attribute vec3 position, normal, tint;
    uniform vec4 camera;
    uniform vec2 scale;
    varying vec3 vColor;
    void main(){
      vec3 p = position - vec3(0.,1.2,0.);
      float depth=p.x*camera.x+p.z*camera.y;
      vec3 eye=vec3(camera.x*camera.w,camera.z,camera.y*camera.w);
      float up=p.y*camera.w-depth*camera.z;
      gl_Position=vec4((p.x*camera.y-p.z*camera.x)*scale.x,up*scale.y,-dot(p,eye)*.065,1.);
      vec3 n=normalize(normal);
      vec3 light=normalize(vec3(-.42,1.,.65));
      float diffuse=max(dot(n,light),0.);
      float fill=max(dot(n,normalize(vec3(1.,.45,-.7))),0.);
      float spec=pow(max(dot(n,normalize(light+eye)),0.),26.);
      float ao=clamp(.88+position.y*.055,.83,1.);
      vColor=tint*(.53+.46*diffuse+.19*fill)*ao+vec3(.17,.21,.19)*spec;
    }`);
  shader(gl.FRAGMENT_SHADER,"precision mediump float; varying vec3 vColor; void main(){gl_FragColor=vec4(vColor,1.);}");
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw new Error("Unable to initialize plant material");
  const data = new Float32Array(plant.length*27);
  let i=0;
  for (const tri of plant) for (const vert of tri) for (const stream of [vert.p,vert.n,vert.c]) {
    data.set(stream,i); i+=3;
  }
  const buffer=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
  gl.useProgram(program);
  for (const [index,name] of ["position","normal","tint"].entries()) {
    const attr=gl.getAttribLocation(program,name);
    gl.enableVertexAttribArray(attr);
    gl.vertexAttribPointer(attr,3,gl.FLOAT,false,36,index*12);
  }
  const cam=gl.getUniformLocation(program,"camera"), scale=gl.getUniformLocation(program,"scale");
  gl.enable(gl.DEPTH_TEST);
  gl.clearColor(0,0,0,0);
  return {
    draw(yaw: number, pitch: number, viewWidth: number, viewHeight: number) {
      gl.viewport(0,0,canvas.width,canvas.height);
      gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      gl.uniform4f(cam,Math.sin(yaw),Math.cos(yaw),Math.sin(pitch),Math.cos(pitch));
      gl.uniform2f(scale,2/viewWidth,2/viewHeight);
      gl.drawArrays(gl.TRIANGLES,0,data.length/9);
    },
    dispose() { gl.deleteBuffer(buffer); shaders.forEach((s)=>gl.deleteShader(s)); gl.deleteProgram(program); },
  };
}

function fallbackRenderer(canvas: HTMLCanvasElement) {
  const context = canvas.getContext("2d");
  return {
    draw(yaw: number, pitch: number, vw: number, vh: number) {
      if (!context) return;
      const s=Math.sin(yaw),c=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);
      const width=canvas.width,height=canvas.height;
      const projected = plant.map((tri)=>{
        let depth=0;
        const points=tri.map(({p})=>{
          const d=p[0]*s+p[2]*c;
          depth+=d*cp+p[1]*sp;
          return [(0.5+(p[0]*c-p[2]*s)/vw)*width,(0.5+(d*sp-(p[1]-1.2)*cp)/vh)*height];
        });
        const {c:color,n} = tri[0];
        const brightness=.61+.41*Math.max(0,-.31*n[0]+.79*n[1]+.51*n[2]);
        return {points,depth,fill:"rgb("+color.map((v)=>Math.min(255,Math.round(255*v*brightness))).join(",")+")"};
      });
      projected.sort((a,b)=>a.depth-b.depth);
      context.clearRect(0,0,width,height);
      for(const {points,fill} of projected) {
        context.beginPath(); context.moveTo(points[0][0],points[0][1]);
        context.lineTo(points[1][0],points[1][1]); context.lineTo(points[2][0],points[2][1]);
        context.closePath(); context.fillStyle=fill; context.fill();
      }
    },
    dispose() {},
  };
}

export default function PlantScene() {
  const canvasRef=useRef<HTMLCanvasElement>(null);
  const camera=useRef({yaw:START_YAW,pitch:START_PITCH});
  const drag=useRef<{x:number;y:number;id:number}|null>(null);
  const redraw=useRef<()=>void>(()=>{});
  const [moved,setMoved]=useState(false);
  const [fallback,setFallback]=useState(false);
  useEffect(()=>{
    const canvas=canvasRef.current;
    if (!canvas) return;
    let renderer: ReturnType<typeof webGLRenderer> = null;
    try { if(!fallback) renderer=webGLRenderer(canvas); } catch { setFallback(true); return; }
    if (!renderer) renderer=fallbackRenderer(canvas);
    let frame=0;
    function render() {
      frame=0;
      const rect=canvas!.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dpr=Math.min(window.devicePixelRatio||1,2.5);
      const w=Math.round(rect.width*dpr),h=Math.round(rect.height*dpr);
      if (canvas!.width!==w || canvas!.height!==h) {canvas!.width=w;canvas!.height=h;}
      const aspect=w/h,viewWidth=Math.max(16.1,9.05*aspect);
      renderer!.draw(camera.current.yaw,camera.current.pitch,viewWidth,viewWidth/aspect);
    }
    redraw.current=()=>{if(!frame) frame=requestAnimationFrame(render);};
    const observer=new ResizeObserver(redraw.current);
    observer.observe(canvas);
    const onLoss=(event:Event)=>{event.preventDefault();setFallback(true);};
    canvas.addEventListener("webglcontextlost",onLoss);
    redraw.current();
    return ()=>{observer.disconnect();cancelAnimationFrame(frame);renderer?.dispose();canvas.removeEventListener("webglcontextlost",onLoss);};
  },[fallback]);
  function orbit(horizontal:number,vertical=0) {
    camera.current.yaw+=horizontal;
    camera.current.pitch=Math.min(0.95,Math.max(0.22,camera.current.pitch+vertical));
    setMoved(true);redraw.current();
  }
  function reset() {camera.current={yaw:START_YAW,pitch:START_PITCH};setMoved(false);redraw.current();}
  return <div className="hp-plant">
    <span className="hp-plant-datum" aria-hidden="true"/>
    <canvas key={fallback?"2d":"3d"} ref={canvasRef} tabIndex={0}
      aria-label="Interactive 3D chiller model. Drag or use arrow keys to orbit. Press Home to reset."
      onPointerDown={e=>{if(e.button!==0)return;drag.current={x:e.clientX,y:e.clientY,id:e.pointerId};e.currentTarget.setPointerCapture(e.pointerId);}}
      onPointerMove={e=>{const d=drag.current;if(!d||d.id!==e.pointerId)return;orbit((e.clientX-d.x)*0.009,(e.clientY-d.y)*0.005);d.x=e.clientX;d.y=e.clientY;}}
      onPointerUp={()=>{drag.current=null;}} onLostPointerCapture={()=>{drag.current=null;}}
      onKeyDown={e=>{if(e.key==="Home"){e.preventDefault();reset();}else if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)){e.preventDefault();orbit(e.key==="ArrowLeft"?-.17:e.key==="ArrowRight"?.17:0,e.key==="ArrowUp"?.08:e.key==="ArrowDown"?-.08:0);}}}
    />
    <div className="hp-plant-controls"><span aria-hidden="true">⤢</span> Drag to orbit
      {moved&&<button type="button" onClick={reset}>Reset view</button>}
    </div>
  </div>;
}
