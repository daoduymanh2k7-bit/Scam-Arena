/* A short hello precedes the authored opening; only a bare greeting is consumed. */
(() => {
  const isGreeting = text => /^(?:(?:alo|alô|a lô|dạ|vâng|ừ|tôi nghe|em nghe|mình nghe|nghe đây)(?: |$))+$/.test(
    text.toLocaleLowerCase('vi').replace(/[.,!?…]+/g, ' ').replace(/\s+/g, ' ').trim());
  const afterHello = text => text.replace(/^(?:alo|alô|a lô)(?=[\s,.!?…:]|$)[\s,.!?…:]*/iu, '').trim() || text;
  const api = {isGreeting, afterHello};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else window.CallOpening = api;
})();
