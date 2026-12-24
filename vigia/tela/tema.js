/* Carrega antes do resto para a página já nascer na cor escolhida. Sem escolha, vale a do computador. */
"use strict";
try {
  const tema = localStorage.getItem("tema");
  if (tema) document.documentElement.dataset.tema = tema;
} catch { /* navegador com armazenamento bloqueado: fica o tema do computador */ }
