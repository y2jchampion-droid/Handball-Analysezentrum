export function viewSwitch(labels, active=0) {
  return `<div class="analysis-switch" role="group" aria-label="Ansicht wählen">${labels.map((label,i)=>
    `<button type="button" data-analysis-view="${i}" aria-pressed="${i===active}">${label}</button>`).join('')}</div>`;
}
export function bindViewSwitch(buttons, panels) {
  buttons.forEach(button=>{
    button.onclick=()=>{
      const active=Number(button.dataset.analysisView);
      buttons.forEach((item,i)=>item.setAttribute('aria-pressed',String(i===active)));
      panels.forEach((panel,i)=>{panel.hidden=i!==active});
    };
  });
}
export function analysisViews(entries) {
  return `<div data-analysis-views>${viewSwitch(entries.map(([label])=>label))}${entries.map(([,html],i)=>
    `<div data-analysis-panel ${i?'hidden':''}>${html}</div>`).join('')}</div>`;
}
export function bindAnalysisViews(root) {
  for(const group of root.querySelectorAll('[data-analysis-views]')){
    bindViewSwitch([...group.querySelectorAll(':scope > .analysis-switch button')],[...group.querySelectorAll(':scope > [data-analysis-panel]')]);
  }
}
