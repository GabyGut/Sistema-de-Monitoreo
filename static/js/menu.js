(function(){
 const btn=document.querySelector('.menu-toggle'), panel=document.querySelector('.menu-panel');
 if(!btn||!panel)return;
 function cerrar(){panel.hidden=true;btn.setAttribute('aria-expanded','false');}
 btn.addEventListener('click',()=>{const abrir=panel.hidden;panel.hidden=!abrir;btn.setAttribute('aria-expanded',String(abrir));});
 document.addEventListener('click',e=>{if(!e.target.closest('.menu-wrap'))cerrar();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')cerrar();});
})();