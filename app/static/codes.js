/* Friday ERP Self-Contained Offline Barcode (Code128) & QR Code (Model 2) + Scanner */
(function(global){
 "use strict";

 /* ==================== 1. CODE 128B BARCODE SVG ==================== */
 var C128=[
  "212222","222122","222221","121223","121322","131222","122213","122312","132212","221213",
  "221312","231212","112232","122132","122231","113222","123122","123221","223211","221132",
  "221231","213212","223112","312131","311222","321122","321221","312212","322112","322211",
  "212123","212321","232121","111323","131123","131321","112313","132113","132311","211313",
  "231113","231311","112133","112331","132131","113123","113321","133121","313121","211331",
  "231131","213113","213311","213131","311123","311321","331121","312113","312311","332111",
  "314111","221411","431111","111224","111422","121124","121421","141122","141221","112214",
  "112412","122114","122411","142112","142211","241211","221114","413111","241112","134111",
  "111242","121142","121241","114212","124112","124211","411212","421112","421211","212141",
  "214121","412121","111143","111341","131141","114113","114311","411113","411311","113141",
  "114131","311141","411131","211412","211214","211232","2331112"
 ];

 function renderBarcodeSVG(text,opts){
  opts=opts||{};
  text=String(text||"").trim();
  if(!text)return "";
  var codes=[104]; // Start B
  var sum=104;
  for(var i=0;i<text.length;i++){
   var ch=text.charCodeAt(i);
   var val=(ch>=32&&ch<=126)?(ch-32):0;
   codes.push(val);
   sum+=val*(i+1);
  }
  codes.push(sum%103);
  codes.push(106); // Stop
  var quiet=10,barH=opts.height||56,scale=opts.scale||2;
  var x=quiet,rects=[];
  codes.forEach(function(c){
   var pat=C128[c];
   for(var j=0;j<pat.length;j++){
    var w=parseInt(pat[j],10)*scale;
    if(j%2===0)rects.push('<rect x="'+x+'" y="6" width="'+w+'" height="'+barH+'" fill="#000"/>');
    x+=w;
   }
  });
  var totalW=x+quiet,totalH=barH+(opts.showText===false?12:28);
  var label=opts.showText===false?'':'<text x="'+(totalW/2)+'" y="'+(barH+22)+'" text-anchor="middle" font-family="monospace,sans-serif" font-size="13" font-weight="700" fill="#000">'+escXml(text)+'</text>';
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+totalW+' '+totalH+'" width="'+Math.min(totalW,320)+'" height="'+totalH+'" style="background:#fff">'+rects.join('')+label+'</svg>';
 }

 /* ==================== 2. PURE JS QR CODE (BYTE MODE, ECC-M) ==================== */
 var GF_EXP=new Array(512),GF_LOG=new Array(256);
 (function(){
  var x=1;
  for(var i=0;i<255;i++){GF_EXP[i]=x;GF_LOG[x]=i;x<<=1;if(x&256)x^=285;}
  for(var i=255;i<512;i++)GF_EXP[i]=GF_EXP[i-255];
 })();
 function gfMul(a,b){return (a&&b)?GF_EXP[GF_LOG[a]+GF_LOG[b]]:0;}
 function rsGen(deg){
  var p=[1];
  for(var i=0;i<deg;i++){
   var q=[1,GF_EXP[i]],res=new Array(p.length+1).fill(0);
   for(var j=0;j<p.length;j++){res[j]^=p[j];res[j+1]^=gfMul(p[j],q[1]);}
   p=res;
  }
  return p;
 }
 function rsRem(data,ecLen){
  var gen=rsGen(ecLen),res=data.concat(new Array(ecLen).fill(0));
  for(var i=0;i<data.length;i++){
   var f=res[i];
   if(f)for(var j=0;j<gen.length;j++)res[i+j]^=gfMul(gen[j],f);
  }
  return res.slice(data.length);
 }
 // Version 1..6 ECC-M tables: [totalDataBytes, ecBytesPerBlock, numBlocks]
 var QR_SPEC=[
  null,
  [16,10,1],[28,16,1],[44,26,1],[64,18,2],[86,24,2],[108,16,4]
 ];
 var QR_ALIGN=[null,[],[6,18],[6,22],[6,26],[6,30],[6,34]];
 function utf8Bytes(str){
  if(window.TextEncoder)return Array.from(new TextEncoder().encode(str));
  var out=[];for(var i=0;i<str.length;i++){out.push(str.charCodeAt(i)&255);}return out;
 }
 function buildQRMatrix(text){
  var bytes=utf8Bytes(String(text||""));
  var ver=1;
  while(ver<=6 && bytes.length+2>QR_SPEC[ver][0])ver++;
  if(ver>6)ver=6;
  var spec=QR_SPEC[ver],totData=spec[0],ecPer=spec[1],blocks=spec[2];
  var bits=[];
  function pushBits(v,len){for(var i=len-1;i>=0;i--)bits.push((v>>i)&1);}
  pushBits(4,4); // Byte mode
  pushBits(Math.min(bytes.length,totData-2),8);
  for(var i=0;i<Math.min(bytes.length,totData-2);i++)pushBits(bytes[i],8);
  pushBits(0,Math.min(4,totData*8-bits.length));
  while(bits.length%8)bits.push(0);
  var data=[];
  for(var i=0;i<bits.length;i+=8){
   var b=0;for(var j=0;j<8;j++)b=(b<<1)|bits[i+j];
   data.push(b);
  }
  var pad=0;
  while(data.length<totData){data.push(pad%2?17:236);pad++;}
  var bLen=Math.floor(totData/blocks),rem=totData%blocks,off=0,dBlocks=[],eBlocks=[];
  for(var b=0;b<blocks;b++){
   var sz=bLen+(b>=blocks-rem?1:0);
   var blk=data.slice(off,off+sz);off+=sz;
   dBlocks.push(blk);eBlocks.push(rsRem(blk,ecPer));
  }
  var stream=[];
  var maxD=Math.max.apply(null,dBlocks.map(function(x){return x.length;}));
  for(var i=0;i<maxD;i++)dBlocks.forEach(function(blk){if(i<blk.length)stream.push(blk[i]);});
  for(var i=0;i<ecPer;i++)eBlocks.forEach(function(eb){stream.push(eb[i]);});

  var size=17+ver*4;
  var m=Array.from({length:size},function(){return new Array(size).fill(null);});
  var fn=Array.from({length:size},function(){return new Array(size).fill(false);});
  function setFn(r,c,v){if(r>=0&&r<size&&c>=0&&c<size){m[r][c]=v?1:0;fn[r][c]=true;}}
  function finder(r,c){
   for(var dr=-1;dr<=7;dr++)for(var dc=-1;dc<=7;dc++){
    var rr=r+dr,cc=c+dc;
    if(rr<0||rr>=size||cc<0||cc>=size)continue;
    var on=(dr>=0&&dr<=6&&dc>=0&&dc<=6)&&(dr===0||dr===6||dc===0||dc===6||(dr>=2&&dr<=4&&dc>=2&&dc<=4));
    setFn(rr,cc,on);
   }
  }
  finder(0,0);finder(0,size-7);finder(size-7,0);
  var ap=QR_ALIGN[ver];
  for(var i=0;i<ap.length;i++)for(var j=0;j<ap.length;j++){
   var ar=ap[i],ac=ap[j];
   if(fn[ar][ac])continue;
   for(var dr=-2;dr<=2;dr++)for(var dc=-2;dc<=2;dc++){
    setFn(ar+dr,ac+dc,Math.max(Math.abs(dr),Math.abs(dc))!==1);
   }
  }
  for(var i=8;i<size-8;i++){if(!fn[6][i])setFn(6,i,i%2===0);if(!fn[i][6])setFn(i,6,i%2===0);}
  setFn(size-8,8,1);
  // Reserve format info
  for(var i=0;i<9;i++){if(!fn[8][i])setFn(8,i,0);if(!fn[i][8])setFn(i,8,0);}
  for(var i=size-8;i<size;i++){setFn(8,i,0);setFn(i,8,0);}
  // Place data bits (mask 0: (r+c)%2===0)
  var bitIdx=0,totalBits=stream.length*8,up=true;
  for(var col=size-1;col>0;col-=2){
   if(col===6)col--;
   for(var step=0;step<size;step++){
    var r=up?(size-1-step):step;
    for(var dc=0;dc<2;dc++){
     var c=col-dc;
     if(fn[r][c])continue;
     var bit=0;
     if(bitIdx<totalBits){bit=(stream[bitIdx>>3]>>(7-(bitIdx&7)))&1;bitIdx++;}
     if((r+c)%2===0)bit^=1;
     m[r][c]=bit;
    }
   }
   up=!up;
  }
  // Format info for ECC-M (00) + mask 0 (000) -> 101010000010010 (0x5412)
  var fmt=0x5412;
  var f1=[[8,0],[8,1],[8,2],[8,3],[8,4],[8,5],[8,7],[8,8],[7,8],[5,8],[4,8],[3,8],[2,8],[1,8],[0,8]];
  var f2=[[size-1,8],[size-2,8],[size-3,8],[size-4,8],[size-5,8],[size-6,8],[size-7,8],[8,size-8],[8,size-7],[8,size-6],[8,size-5],[8,size-4],[8,size-3],[8,size-2],[8,size-1]];
  for(var i=0;i<15;i++){
   var b=(fmt>>(14-i))&1;
   m[f1[i][0]][f1[i][1]]=b;
   m[f2[i][0]][f2[i][1]]=b;
  }
  return m;
 }

 function renderQRSVG(text,opts){
  opts=opts||{};
  var m=buildQRMatrix(text),sz=m.length,quiet=3,px=opts.scale||5;
  var dim=(sz+quiet*2)*px;
  var path=[];
  for(var r=0;r<sz;r++){
   for(var c=0;c<sz;c++){
    if(m[r][c])path.push('M'+((c+quiet)*px)+','+((r+quiet)*px)+'h'+px+'v'+px+'h-'+px+'z');
   }
  }
  var w=opts.size||160;
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+dim+' '+dim+'" width="'+w+'" height="'+w+'" shape-rendering="crispEdges"><rect width="'+dim+'" height="'+dim+'" fill="#fff"/><path d="'+path.join('')+'" fill="#000"/></svg>';
 }

 function escXml(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}

 function downloadSVGAsPNG(svgContainer,filename){
  var svg=svgContainer.querySelector('svg');if(!svg)return;
  var xml=new XMLSerializer().serializeToString(svg);
  var img=new Image();
  img.onload=function(){
   var c=document.createElement('canvas');
   c.width=(svg.viewBox.baseVal.width||svg.clientWidth||300)*2;
   c.height=(svg.viewBox.baseVal.height||svg.clientHeight||180)*2;
   var ctx=c.getContext('2d');ctx.fillStyle='#ffffff';ctx.fillRect(0,0,c.width,c.height);
   ctx.drawImage(img,0,0,c.width,c.height);
   var a=document.createElement('a');a.download=filename||'code.png';a.href=c.toDataURL('image/png');a.click();
  };
  img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(xml);
 }

 function printCodeLabel(title,sub,svgHTML){
  var w=window.open('','_blank','width=420,height=340');
  if(!w)return;
  w.document.write('<!doctype html><html dir="rtl"><head><meta charset="utf-8"><title>'+escXml(title)+'</title>'
   +'<style>body{font-family:Segoe UI,Tahoma,sans-serif;text-align:center;padding:16px}h3{margin:0 0 4px;font-size:16px}.sub{color:#475569;font-size:13px;margin-bottom:8px}@media print{button{display:none}}</style></head>'
   +'<body><h3>'+escXml(title)+'</h3><div class="sub">'+escXml(sub)+'</div><div>'+svgHTML+'</div>'
   +'<br><button onclick="window.print()">طباعة / Print</button></body></html>');
  w.document.close();
  setTimeout(function(){w.focus();w.print();},250);
 }

 /* ==================== 3. CAMERA + FILE + USB SCANNER ==================== */
 function beep(ok){
  try{
   var ctx=new (window.AudioContext||window.webkitAudioContext)();
   var osc=ctx.createOscillator(),g=ctx.createGain();
   osc.type=ok?'sine':'sawtooth';osc.frequency.value=ok?1040:260;
   g.gain.value=0.08;osc.connect(g);g.connect(ctx.destination);
   osc.start();osc.stop(ctx.currentTime+(ok?0.09:0.18));
  }catch(e){}
 }

 function startCameraScanner(videoEl,onCode,onStatus){
  var active=true,stream=null,raf=0;
  function stop(){
   active=false;if(raf)cancelAnimationFrame(raf);
   if(stream){stream.getTracks().forEach(function(t){t.stop();});stream=null;}
  }
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia){
   onStatus(window.tr('الكاميرا غير مدعومة في هذا المتصفح - استخدم الماسح الضوئي USB أو الإدخال اليدوي'),'err');
   return {stop:stop};
  }
  var hasDetector=('BarcodeDetector' in window);
  var detector=null;
  if(hasDetector){
   try{
    detector=new BarcodeDetector({formats:['qr_code','ean_13','ean_8','code_128','code_39','upc_a','upc_e']});
   }catch(e){detector=null;}
  }
  navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'}})
   .then(function(s){
    if(!active){s.getTracks().forEach(function(t){t.stop();});return;}
    stream=s;videoEl.srcObject=s;videoEl.play();
    if(!detector){
     onStatus(window.tr('تم فتح الكاميرا لكن التعرف التلقائي غير متاح بهذا المتصفح - استخدم ماسح USB أو التقط/ارفع صورة أو أدخل الكود يدوياً'),'err');
     return;
    }
    onStatus(window.tr('وجّه الكاميرا نحو الباركود أو رمز QR...'),'info');
    var lastCode='',lastAt=0;
    function tick(){
     if(!active)return;
     if(videoEl.readyState>=2){
      detector.detect(videoEl).then(function(codes){
       if(codes && codes.length){
        var val=codes[0].rawValue;
        var now=Date.now();
        if(val && (val!==lastCode || now-lastAt>2000)){
         lastCode=val;lastAt=now;beep(true);onCode(val);
        }
       }
      }).catch(function(){}).finally(function(){if(active)raf=requestAnimationFrame(tick);});
     }else{
      raf=requestAnimationFrame(tick);
     }
    }
    raf=requestAnimationFrame(tick);
   })
   .catch(function(){
    onStatus(window.tr('تم رفض إذن الكاميرا أو الكاميرا غير متصلة'),'err');
   });
  return {stop:stop};
 }

 function scanImageFile(file,onCode,onErr){
  if(!file)return;
  if(!('BarcodeDetector' in window)){
   onErr(window.tr('قراءة الصور بالكاميرا غير مدعومة في هذا المتصفح - أدخل الكود يدوياً'));return;
  }
  var img=new Image();
  img.onload=function(){
   var det=new BarcodeDetector({formats:['qr_code','ean_13','ean_8','code_128','code_39','upc_a','upc_e']});
   det.detect(img).then(function(codes){
    if(codes&&codes.length){beep(true);onCode(codes[0].rawValue);}
    else{beep(false);onErr(window.tr('لم يتم العثور على باركود أو رمز QR في الصورة'));}
   }).catch(function(){onErr(window.tr('تعذر تحليل الصورة'));});
  };
  img.src=URL.createObjectURL(file);
 }

 global.FridayCodes={
  renderBarcodeSVG:renderBarcodeSVG,
  renderQRSVG:renderQRSVG,
  downloadSVGAsPNG:downloadSVGAsPNG,
  printCodeLabel:printCodeLabel,
  startCameraScanner:startCameraScanner,
  scanImageFile:scanImageFile,
  beep:beep
 };
})(window);
