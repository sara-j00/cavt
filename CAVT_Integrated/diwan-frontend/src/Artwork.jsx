import React from 'react'

export function Brand(){
  return <div className="logo" dir="ltr">
    <svg width="41" height="41" viewBox="0 0 44 44" aria-hidden="true">
      <rect width="44" height="44" rx="13" fill="#ee4056"/>
      <path d="M10 10h11a12 12 0 0 1 0 24H10l6-5h5a7 7 0 1 0 0-14h-5Z" fill="white"/>
      <path d="M10 14l5 4v9l-5 4z" fill="#ffdbce"/>
    </svg>
    <div>Diwan<small>CAVT · JORDAN</small></div>
  </div>
}

// A layered, deterministic cityscape, scaled as one illustration.
export const Amman=React.memo(function Amman(){
  function hill(y,amplitude,start,front,side,lit){
    // Batch the skyline by paint color, keeping hundreds of windows out of the DOM.
    let walls='',shadows='',lights='';
    for(let i=0;i<32;i++){
      const x=i*25-10, top=Math.round(y+Math.sin(i/5+start)*amplitude-37-(i*13+start)%31);
      walls+='M'+x+' '+top+'h4v-4h9v4h12v180h-25Z';
      shadows+='M'+(x+19)+' '+top+'l6 3v177h-6Z';
      for(let w=0;w<6;w++){
        const windowPath='M'+(x+4+w%2*8)+' '+(top+8+Math.floor(w/2)*12)+'h4v6h-4Z';
        if((w+i+start)%4)shadows+=windowPath;
        else lights+=windowPath;
      }
    }
    return <><path d={walls} fill={front}/><path d={shadows} fill={side}/><path d={lights} fill={lit}/></>
  }
  return <svg className="city" aria-hidden="true" viewBox="0 0 760 560" fill="none">
    <defs>
      <linearGradient id="dusk" x2="0" y2="1"><stop stopColor="#773042" stopOpacity="0"/><stop offset=".46" stopColor="#c46b79"/><stop offset=".77" stopColor="#ffae76"/></linearGradient>
      <linearGradient id="sun" x2="0" y2="1"><stop stopColor="#fff1c7"/><stop offset="1" stopColor="#ff9e70"/></linearGradient>
      <linearGradient id="stone"><stop stopColor="#a85b62"/><stop offset=".45" stopColor="#744460"/><stop offset="1" stopColor="#4b3556"/></linearGradient>
      <path id="tree" d="M0 0c-2-20-12-11-9-46S0-99 0-99s7 26 9 53S4-19 3 0Z"/>
    </defs>
    <path fill="url(#dusk)" d="M0 0h760v560H0z"/>
    <circle cx="271" cy="288" r="105" fill="url(#sun)"/>
    {[127,155,192].map(r=><circle key={r} cx="271" cy="288" r={r} stroke="#ffdfaf" opacity=".23"/>)}
    <path d="M0 301Q65 261 141 310T333 305T576 280T760 272V560H0Z" fill="#b86670"/>
    <path d="M0 311Q124 286 267 353Q362 383 551 298L760 322V560H0Z" fill="#975670"/>
    <path d="M93 218q9-4 17 3 6-12 17-12M138 237q8-2 12 3 6-8 14-8M365 150q10-2 16 5 4-10 16-10" stroke="#3a3053" strokeWidth="2.6" strokeLinecap="round"/>
    {hill(378,36,3,'#a96068','#8c4f66','#ffd39b')}
    {hill(424,37,1,'#804863','#653e5e','#ffbf81')}
    <path fill="#533655" d="M0 455 334 381l54-35 37-5 10-13 179 2 77 25 69-46v251H0Z"/>
    <g fill="url(#stone)">
      {[439,508,577].map((x,i)=><g key={x} transform={'translate('+x+' '+(i===2?53:0)+')'}>
        <path d="M-17 339l4-171h26l4 171zM-23 168v-9h46v9zM-21 325h42v10h-42z"/>
        <path d="M-11 175l-3 145m9-145-1 145" stroke="#eaa179" opacity=".7" strokeWidth="2"/>
        <path d="M-18 198h34m-34 55h34m-34 50h34" stroke="#543650" strokeWidth="2"/>
      </g>)}
      <path d="M406 158v-20h133v20zM402 138v-9h141v9zM412 336h211v9H412Z"/>
    </g>
    <g fill="#423154"><use href="#tree" x="655" y="348"/><use href="#tree" x="681" y="369"/><use href="#tree" x="402" y="377"/></g>
    {hill(482,47,6,'#513044','#392436','#ffb979')}
    <path d="M0 415Q182 484 336 493T760 407V560H0Z" fill="#301e2c"/>
    <g fill="#301e2c"><use href="#tree" x="60" y="466"/><use href="#tree" x="86" y="485"/><use href="#tree" x="707" y="449"/></g>
  </svg>
})

export function Book(){
  return <svg className="book" width="194" height="114" viewBox="0 0 194 114" fill="none" aria-hidden="true">
    <ellipse cx="98" cy="101" rx="59" ry="5" fill="#584564" opacity=".09"/>
    <circle cx="97" cy="64" r="50" fill="#ffe5dc"/>
    <path d="M43 49q24-4 54 11 30-15 54-11l8 46q-31-5-62 6-31-11-62-6z" fill="#353358"/>
    <path d="M47 44q29-1 50 15 21-16 50-15l7 47q-31-3-57 8-26-11-57-8Z" fill="#ec5261"/>
    <path d="M51 37q25-2 46 19v41Q77 85 44 86z" fill="#fff" stroke="#eabac0"/>
    <path d="M143 37q-25-2-46 19v41q20-12 53-11Z" fill="#fff4e9" stroke="#eabac0"/>
    <path d="M54 38q28 2 43 18v40Q84 76 60 71Z" fill="#fff9f6"/>
    <path d="M97 96V56q11-22 38-26l6 47q-27 2-44 19" fill="#fff" stroke="#f4c9bb"/>
    <path d="M62 51q16 2 26 12m-27-3q17 3 26 11m20-11q9-10 21-12m-21 21q9-10 22-12m-21 21q9-9 22-12" stroke="#e3c0bb" strokeWidth="2.5" strokeLinecap="round"/>
    <path d="M97 7q3 18 19 21-16 2-19 21-3-19-19-21Q94 25 97 7Z" fill="#d82f51"/>
    <path d="M132 6q1 9 9 10-8 2-9 11-2-9-9-11 7-1 9-10M24 52q1 8 8 9-7 2-8 10-1-8-8-10 7-1 8-9" fill="#f6993c"/>
    <circle cx="56" cy="23" r="4" fill="#58afa9"/><circle cx="167" cy="47" r="3.5" fill="#8970cc"/>
  </svg>
}

