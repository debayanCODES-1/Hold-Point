import { useCallback, useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import "./capture.css";

type CaptureProps = {
  mode: "qr" | "photo";
  onResult: (value: string) => void;
  onClose: () => void;
};

// Only a Hold Point spot payload can leave the local scanner.
const isAnchor = (text: string) => /^HP1\|spot:[A-Za-z0-9][A-Za-z0-9_-]{0,63}\|[0-9A-F]{8}$/.test(text);

export default function Capture({mode, onResult, onClose}: CaptureProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const preview = useRef<HTMLCanvasElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const token = useRef(0);
  const [state, setState] = useState<"idle"|"starting"|"active"|"captured">("idle");
  const [message, setMessage] = useState("");
  const [manual, setManual] = useState("");
  const [manualOpen, setManualOpen] = useState(false);
  const qr = mode === "qr";

  const stop = useCallback(() => {
    token.current++;
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
  }, []);

  useEffect(() => {
    const panel = dialog.current;
    panel?.showModal();
    const onHide = () => {
      if (document.hidden) {
        stop();
        setState("idle");
      }
    };
    document.addEventListener("visibilitychange", onHide);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onHide);
      panel?.close();
    };
  }, [stop]);

  async function start() {
    stop();
    const request = token.current;
    setMessage(""); setState("starting");
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("Camera access requires HTTPS or localhost.");
      }
      const camera = await navigator.mediaDevices.getUserMedia({
        video: {facingMode: {ideal:"environment"}, width: {ideal:1280}, height: {ideal:720}},
        audio: false,
      });
      if (request!==token.current || !video.current) {
        camera.getTracks().forEach(track=>track.stop()); return;
      }
      stream.current = camera;
      video.current.srcObject = camera;
      await video.current.play();
      if (request===token.current) setState("active");
    } catch (error) {
      if (request!==token.current) return;
      stop(); setState("idle");
      const manualHint = qr ? " You can enter the printed QR payload below." : " Choose a project fixture to continue.";
      const hint = error instanceof DOMException && error.name === "NotAllowedError"
        ? "Camera permission was declined." : !navigator.mediaDevices?.getUserMedia
          ? "Camera access requires HTTPS or localhost." : "The camera could not be opened.";
      setMessage(hint + manualHint);
    }
  }

  useEffect(() => {
    if (!qr || state!=="active") return;
    const frame = document.createElement("canvas");
    const ctx = frame.getContext("2d", {willReadFrequently:true});
    if (!ctx) return;
    const scan = window.setInterval(() => {
      const live = video.current;
      if (!live || live.readyState<2 || !live.videoWidth) return;
      frame.width = Math.min(live.videoWidth,720);
      frame.height = Math.max(1,Math.round(frame.width*live.videoHeight/live.videoWidth));
      ctx.drawImage(live,0,0,frame.width,frame.height);
      const pixels = ctx.getImageData(0,0,frame.width,frame.height);
      const tag = jsQR(pixels.data, pixels.width, pixels.height, {inversionAttempts:"attemptBoth"});
      if (tag && isAnchor(tag.data)) {
        clearInterval(scan); stop(); setState("idle"); onResult(tag.data);
      } else if (tag) setMessage("Point the camera at a Hold Point spot QR.");
    }, 140);
    return () => { clearInterval(scan); frame.width=0; frame.height=0; };
  }, [onResult, qr, state, stop]);

  function takePhoto() {
    const live = video.current;
    const canvas = preview.current;
    if (!live?.videoWidth || !canvas) {setMessage("Wait for the camera to focus, then try again."); return;}
    // Capture only a tiny, anonymized raster. A full-resolution still is never created.
    canvas.width=6;
    canvas.height=Math.max(2,Math.round(6*live.videoHeight/live.videoWidth));
    const ctx=canvas.getContext("2d");
    if (!ctx) {setMessage("A private preview could not be created.");return;}
    ctx.drawImage(live,0,0,canvas.width,canvas.height);
    stop(); setState("captured"); setMessage("");
  }
  function close() {stop();onClose();}
  return <dialog className="hp-capture" ref={dialog}
    aria-labelledby="hp-capture-title" onCancel={e=>{e.preventDefault();close();}}
    onClick={e=>{if(e.target===dialog.current)close();}}>
    <div className="hp-capture-inner">
      <div className="hp-capture-top">
        <h2 id="hp-capture-title">{qr?"Scan spot QR":"Private camera capture"}</h2>
        <button className="hp-close-capture" aria-label="Close camera" onClick={close}>×</button>
      </div>
      <p>{qr?"Center the printed project QR in the frame.":"This demo checks project fixtures. A personal capture stays on this device and returns CAN’T VERIFY."}</p>
      <div className={"hp-camera-stage "+(qr?"is-qr":"is-private")}>
        <video ref={video} autoPlay playsInline muted aria-label={qr?"Local QR camera view":"Blurred local camera view"} hidden={state!=="active"}/>
        <canvas ref={preview} hidden={state!=="captured"} aria-label="Anonymized capture preview"/>
        {state!=="active" && state!=="captured" && <span className="hp-lens-icon" aria-hidden="true"/>}
        {qr && state==="active" && <span className="hp-qr-guide" aria-hidden="true"/>}
      </div>
      {message && <p role="status" className="hp-capture-status">{message}</p>}
      {state==="idle" || state==="starting" ? <button className="hp-capture-main" onClick={start} disabled={state==="starting"}>{state==="starting"?"Opening camera…":"Enable camera"}</button> :
        state==="captured" ? <div className="hp-capture-actions"><button onClick={start}>Retake</button><button className="hp-capture-main" onClick={()=>onResult("camera/unverified")}>Check capture</button></div> :
        qr ? <button className="hp-capture-secondary" onClick={()=>{stop();setState("idle");}}>Stop camera</button> :
        <button className="hp-capture-main" onClick={takePhoto}>Capture private frame</button>}
      {qr && <div className="hp-manual-qr">
        <button className="hp-manual-toggle" onClick={()=>setManualOpen(!manualOpen)} aria-expanded={manualOpen}>Enter QR payload manually</button>
        {manualOpen && <form onSubmit={e=>{
          e.preventDefault();
          if (!isAnchor(manual.trim())) {setMessage("Enter the full HP1 spot payload and its eight-digit checksum.");return;}
          stop();onResult(manual.trim());
        }}><label htmlFor="hp-anchor-code">Printed QR payload</label><input id="hp-anchor-code" value={manual} onChange={e=>setManual(e.target.value)} autoCapitalize="off" spellCheck={false} maxLength={104} placeholder="HP1|spot:…|…"/>
        <button type="submit">Resolve spot</button></form>}
      </div>}
    </div>
  </dialog>;
}
