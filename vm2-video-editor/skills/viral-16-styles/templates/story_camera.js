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
  return {palettes,shot,layer,glow};
})();
