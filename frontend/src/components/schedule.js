import { api } from '../api/workspace.js';
import { granules } from '../constants/enums.js';
import { bindForm, notice } from '../hooks/forms.js';
import { escapeHtml as e } from '../utils/format.js';
import { table } from './common/table.js';

const keys = Object.keys(granules);

const columns = [
  { key: 'sample_id', label: '待试配批次' },
  { key: 'weighing', label: '四色领料（g）' },
  { key: 'deviation_pp', label: '配比偏差（百分点）' },
  { key: 'status', label: '状态' },
  { key: 'actions', label: '领料确认' },
];

export function scheduleSection(run, planData, account) {
  const { stock, tolerance, plan } = planData;
  const analyst = account.role === 'analyst';
  const stockForm = analyst ? `
    <details class="details"><summary>收料登记${stock.updated_by ? `（上次由 ${e(stock.updated_by)} 更新）` : ''}</summary>
    <form id="stock-form">
      ${keys.map(key => `<label>${granules[key]}余料（g）<input name="${key}" type="number" min="0" max="10000000" step="1" value="${stock[key]}" required></label>`).join('')}
      <div class="form-error" data-error role="alert"></div><button type="submit">保存余料</button>
    </form></details>` : '';
  const planForm = analyst ? `
    <form id="plan-form">
      <label>整克偏差限（百分点）<input name="tolerance" type="number" min="${tolerance.min}" max="${tolerance.max}" step="0.1" value="${plan?.tolerance ?? tolerance.default}" required></label>
      <div class="form-error" data-error role="alert"></div><button type="submit">${plan ? '按余料重算排单' : '生成排单'}</button>
    </form>` : '';
  const orders = plan?.orders ?? [];
  const board = plan ? `
    <dl class="metrics">
      <div><dt>排单版本</dt><dd>第 ${plan.version} 版</dd></div>
      <div><dt>可开工</dt><dd>${orders.length} 单</dd></div>
      <div><dt>暂缓</dt><dd>${plan.deferred.length} 单</dd></div>
      <div><dt>四色总偏差</dt><dd>${plan.deviation} g</dd></div>
    </dl>
    ${table(columns, orders, (row, column) => {
      if (column.key === 'status') return row.status === 'confirmed' ?
        e(`${row.line} 号线已确认 · ${row.actor}`) : '待确认';
      if (column.key === 'actions') {
        if (!analyst || row.status === 'confirmed') return '';
        return [1, 2].map(line => `<button class="quiet" type="button" data-confirm="${line}"
          data-sample="${e(row.sample_id)}">${line} 号线确认</button>`).join(' ');
      }
      return e(row[column.key]);
    })}
    ${plan.deferred.length ? `<p class="muted">暂缓：${plan.deferred.map(item => `${e(item.sample_id)}（${e(item.reason)}）`).join('、')}</p>` : ''}
    <details class="details"><summary>排单说明</summary><ul>${plan.notes.map(note => '<li>' + e(note) + '</li>').join('')}</ul></details>`
    : '<p class="muted">还没有排单。分析员按当前四色余料生成排单后，两条产线在此确认领料。</p>';
  return {
    html: `<h3>排单领料</h3>
      <dl class="metrics">${keys.map(key => `<div><dt>${granules[key]}余料</dt><dd>${stock[key]} g</dd></div>`).join('')}</dl>
      ${stockForm}${planForm}${board}`,
    mount(root, refresh) {
      bindForm(root, 'stock-form', async data => {
        await api.saveStock(Object.fromEntries(keys.map(key => [key, Number(data.get(key))])));
        notice('已登记四色余料。');
        refresh();
      });
      bindForm(root, 'plan-form', async data => {
        await api.createPlan(run.id, { tolerance: Number(data.get('tolerance')) });
        notice('已生成排单。');
        refresh();
      });
      root.querySelectorAll('[data-confirm]').forEach(button => {
        button.onclick = async () => {
          button.disabled = true;
          try {
            const result = await api.confirm(plan.id, { line: Number(button.dataset.confirm), sample_id: button.dataset.sample });
            notice(result.duplicate ? '该请求已确认过，未重复扣料。' : `已确认 ${button.dataset.sample} 领料。`);
          } catch (problem) {
            notice(problem.message, 'error');
          }
          refresh();
        };
      });
    },
  };
}
