// Inline in the standalone Canvas2D scene. World units are 720 x 1280.
const storyCamera = (() => {
  const palettes = {
    daylight: { sky:'#5dbfff', shade:'#464282', light:'#ffe593', accent:'#d93e30', trim:'#117a74' },
    interior: { sky:'#79cad3', shade:'#532c55', light:'#ffbd54', accent:'#d7432d', trim:'#146474' },
    night: { sky:'#2546a7', shade:'#372454', light:'#ff9d33', accent:'#ed5546', trim:'#2bd3bc' }
  };
  const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
  // Poses are [world focus x, world focus y, magnification].
  // protect is the current union of critical faces/hands, not the full set.
  function shot(t, start, end, from, to, protect) {
    const u = clamp((t - start) / Math.max(.001, end - start), 0, 1);
    const s = u*u*u*(10 + u*(-15 + 6*u));
    const [x,y,z] = from.map((v,i) => v + (to[i]-v)*s);
    const {left,top,right,bottom} = protect;
    const scale = Math.min(z, 570 / Math.max(1,right-left), 770 / Math.max(1,bottom-top));
    const tx = clamp(335-x*scale, 50-left*scale, 620-right*scale);
    const ty = clamp(475-y*scale, 90-top*scale, 860-bottom*scale);
    return {scale,tx,ty};
  }
  function layer(ctx, pose, depth, draw) {
    const {scale,tx,ty} = pose;
    ctx.save();
    try {
      ctx.translate(tx*depth + 335*(1-scale)*(1-depth), ty*depth + 475*(1-scale)*(1-depth));
      ctx.scale(scale, scale);
      draw();
    } finally { ctx.restore(); }
  }
  function glow(ctx,x,y,r,color) {
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    const g = ctx.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,color+'a0');
    g.addColorStop(.38,color+'46');
    g.addColorStop(1,color+'00');
    ctx.fillStyle = g;
    ctx.fillRect(x-r,y-r,2*r,2*r);
    ctx.restore();
  }
  // Cut to a new shot, not a slow push from the previous wide framing.
  // Pass only the focus subject's current world-space bounds including hair.
  function detail(t, start, end, bounds, kind = 'reaction', gaze = 0) {
    const {left, top, right, bottom} = bounds;
    const width = right - left, height = bottom - top;
    if (!(width > 0 && height > 0)) throw new Error('Invalid detail bounds');
    const size = kind === 'reaction' ? 305 : 420;
    const z = Math.min(size / width, 590 / height);
    const x = (left + right) / 2 + clamp(gaze, -1, 1) * 42 / z;
    const y = (top + bottom) / 2 + (kind === 'reaction' ? 75 : 0) / z;
    return shot(t, start, start + (end-start)*.55, [x,y,z*.91], [x,y,z], bounds);
  }
  // A connected two-link arm or leg. Reuse the returned wrist as the prop anchor.
  function limb(x, y, targetX, targetY, upper, lower, bend = 1) {
    const dx = targetX-x, dy = targetY-y;
    const d = clamp(Math.hypot(dx,dy), Math.abs(upper-lower)+.001, upper+lower-.001);
    const axis = Math.atan2(dy,dx);
    const angle = axis + Math.sign(bend) * Math.acos(clamp(
      (upper*upper + d*d - lower*lower)/(2*upper*d), -1, 1));
    return {jointX:x+upper*Math.cos(angle), jointY:y+upper*Math.sin(angle),
            tipX:x+d*Math.cos(axis), tipY:y+d*Math.sin(axis)};
  }
  // Interpolate arbitrary pose values at absolute times, not wall-clock frames.
  function poseAt(t, keys) {
    if (t <= keys[0][0]) return keys[0].slice(1);
    for (let i=1; i<keys.length; i++) {
      const a=keys[i-1], b=keys[i];
      if (t > b[0]) continue;
      const u=(t-a[0])/(b[0]-a[0]);
      return a.slice(1).map((v,j)=>v+(b[j+1]-v)*u*u*(3-2*u));
    }
    return keys[keys.length-1].slice(1);
  }
  return {palettes,shot,layer,glow,detail,limb,poseAt};
})();
