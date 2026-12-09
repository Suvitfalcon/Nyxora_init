(function(root) {
  'use strict';
  const rules = typeof module !== 'undefined' && module.exports ? require('./rules.json') : root.NyxoraRules;
  const placeholder = /^(?:\$|%|<|\{|YOUR[_-]|EXAMPLE[_-]|PLACEHOLDER|REPLACE[_-]?ME|CHANGE[_-]?ME|os\.environ|os\.getenv|process\.env|import\.meta\.env|getenv\(|env\(|config\.|settings\.|None$|null$|undefined$)/i;
  function scan(text) {
    if (typeof text !== 'string' || text.length > 256000) throw new Error('Scan limit: 256,000 characters');
    const found = [];
    for (const rule of rules) {
      const regex = new RegExp(rule.pattern, (rule.flags || '') + 'gd');
      for (const match of text.matchAll(regex)) {
        const group = rule.group || 0, value = match[group];
        if (rule.id === 'assignment' && placeholder.test(value)) continue;
        if (rule.id === 'openai' && value.startsWith('sk-ant-')) continue;
        const [start, end] = match.indices[group];
        if (found.some(x => start < x.end && end > x.start)) continue;
        const before = text.slice(0, start);
        found.push({rule:rule.id, line:before.split('\n').length, column:start-before.lastIndexOf('\n'), start, end, value});
        if (found.length >= 200) return found.sort((a,b) => a.start-b.start);
      }
    }
    return found.sort((a,b) => a.start-b.start);
  }
  function sanitize(text) {
    text = String(text).slice(0,256000);
    for (const m of scan(text).reverse()) text = text.slice(0,m.start) + '[REDACTED]' + text.slice(m.end);
    return text;
  }
  const api = {scan, sanitize, rules};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.NyxoraDetector = api;
})(globalThis);
