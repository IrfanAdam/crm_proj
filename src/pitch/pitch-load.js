/* ADAM/PAGE — src/pitch/pitch-load.js · pitch shell: fetch fragments */
// Export map: fetch [data-pitch-docs] in order · inject · init pain filter.
// Helpers live in pitch-load-ui.js (loaded before this file).
// — Section: fetch + inject —
function pitchLoad(el){
  var docs=el.dataset.pitchDocs.split(" ");
  var jobs=docs.map(function(d){return fetch(d).then(function(r){if(!r.ok){console.warn("[pitch] skip "+r.status+" "+d);return ""; }return r.text();}).catch(function(){console.warn("[pitch] skip failed fetch "+d);return ""; });});
  return Promise.all(jobs).then(function(parts){parts=parts.filter(function(p){return p; });if(!parts.length) return;el.innerHTML=parts.join("\n");});
}
var pitchMounts=document.querySelectorAll("[data-pitch-docs]");
var pitchJobs=Array.prototype.map.call(pitchMounts,pitchLoad);
Promise.all(pitchJobs).then(function(){
  document.dispatchEvent(new Event("ds:doc"));
  initPitchFilter();
  initFramedClose();
});
