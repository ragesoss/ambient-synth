// Eight small prints for the tune shelf. These belong to the tunes across arrangements.
const repeat = (n, draw) => Array.from({length:n}, (_,i) => draw(i)).join("");
const disc = (x,y,r,color) => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + color + '"/>';
const sleeves = {
  "Mode Collapse": ["A quick fiddle waltz", "#f69a52", "#181533",
    disc(50,49,39,"#f45134") +
    repeat(10,i => '<ellipse cx="50" cy="' + (49 + i * 2.5) + '" rx="' + (39 - i * 3.1) +
      '" ry="' + (39 - i * 3.1) + '" stroke="' + (i % 2 ? "#ffcb77" : "#ed5735") + '" stroke-width="3.4"/>') +
    repeat(9,i => '<path d="M0 ' + (52 + i * 6) + ' h100" stroke="#181533" stroke-width="' + (1 + i * .45) + '"/>')],
  "Big Sciota": ["An old-time dobro reel", "#6acaad", "#e8dfbd",
    disc(67,27,16,"#e7784c") +
    repeat(7,i => '<path d="M-5 ' + (11+i*8) + ' Q25 ' + (7+i*5) + ' 45 ' + (32+i*6) +
      ' T112 ' + (14+i*8) + ' V110 H-5Z" fill="' + ["#64b5a6","#3f9289","#26666a","#17405c"][Math.min(i,3)] + '"/>') +
    '<path fill="#9be6cd" d="M66 47C-6 61 110 61 56 73S14 91 39 102H90C5 80 113 82 83 65S13 57 66 47"/>'],
  "Cedar Point Reel": ["A flatpicked guitar reel", "#ffc843", "#f9bb46",
    disc(37,32,22,"#ee532e") +
    repeat(9,i => {
      const x = (i*37)%110, y = (i*17)%58 + 10;
      return '<path fill="' + ["#086155","#0e392e","#153632"][i%3] + '" d="M' + x + ' ' + y +
        ' l-12 34h5l-11 22h6l-14 34h52l-14-34h6l-11-22h5Z"/>';
    })],
  "Cognitive Surrender": ["A minor tune with swing", "#cdabfb", "#361d54",
    repeat(15,i => disc(50+13*Math.sin(i*.42),50+8*Math.cos(i*.45),59-i*3.95, i%2 ? "#c1a4ee" : "#411d58")) +
    disc(50,50,11,"#ff7645")],
  "Down Yonder": ["A string band song from 1921", "#ffc155", "#f7d992",
    disc(75,22,14,"#d85636") +
    repeat(7,i => '<g transform="translate(' + (i*17-8) + ' ' + (5+ i*11.5) + ')">' +
      '<path fill="#d65a36" d="M0 0h17v105H0Z"/><path fill="#293337" d="M0 0l-19 21v99l19-20Z"/>' +
      '<path fill="#fff1c4" d="M0 0h17L-2 21h-17Z"/></g>')],
  "Perplexity Waltz": ["A slow harmonica waltz", "#f698ae", "#7f2342",
    repeat(3,i => '<g transform="rotate(' + i*120 + ' 50 50)">' +
      repeat(8,j => '<ellipse cx="50" cy="' + (30 + j*2) + '" rx="' + (27 - j*2.6) +
        '" ry="' + (31 - j*1.85) + '" stroke="' + ["#ffa5aa","#ffc294","#f7bbd6"][i] + '" stroke-width="1.7"/>') + '</g>') +
    disc(50,50,6,"#ffe5b0")],
  "Red Wing": ["A dobro song from 1907", "#e34d38", "#f3deb5",
    repeat(9,i => '<path transform="translate(' + (-9+i*10) + ' ' + (25+i*7) + ')" fill="' +
      (i%3 === 0 ? "#191d28" : "#d8392c") + '" d="M0 0Q31 5 72-50Q49-5 0 13Z"/>')],
  "Solventless Hop": ["A swinging banjo tune", "#b8da67", "#83cbac",
    repeat(4,y => repeat(4,x => '<g transform="translate('+(x*28-4)+' '+(y*30+4)+') rotate('+
      ((x+y*2)%4)*90+' 13 12)"><path d="M0 1h24a24 24 0 0 1-24 24Z" fill="'+
      ["#133940","#f4e799","#106d63"][(x+y*2)%3]+'"/>'+disc(20,20,5,x===y?"#fa6035":"#f9f5bd")+'</g>'))],
};
export const descriptionOf = tune => sleeves[tune.tune]?.[0] || tune.about;
export function jacket(name) {
  const [,label,ground,print] = sleeves[name] || ["","#ffc263","#225446",disc(50,50,32,"#ffc263")];
  return '<span class="record" style="--label:' + label + '" aria-hidden="true">' +
    '<svg class="cover" viewBox="0 0 100 100"><rect width="100" height="100" fill="' + ground + '"/>' +
    print + '<rect width="100" height="100" filter="url(#grain)" opacity=".23"/></svg></span>';
}
