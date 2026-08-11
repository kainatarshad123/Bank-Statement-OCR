// ==========================================================================
// LEDGERLY — mock data + rendering
// ==========================================================================

const STATEMENTS = [
  {
    id: "STM-2026-0114", client: "Northwind Trading Co.", amount: 18420.00,
    status: "outstanding", issued: "Jul 12, 2026", due: "Aug 11, 2026",
    clientAddr: "44 Harborview Road, Suite 6\nPortsmouth, NH 03801",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "Jun 1 – Jun 30, 2026",
    items: [
      { desc: "Consulting services", sub: "Q2 engagement, 42 hrs @ $185/hr", qty: "42.0", rate: "185.00", amount: "7,770.00" },
      { desc: "Software licensing", sub: "Annual seat renewal ×6", qty: "6", rate: "540.00", amount: "3,240.00" },
      { desc: "Infrastructure hosting", sub: "Dedicated cluster, June", qty: "1", rate: "5,910.00", amount: "5,910.00" },
      { desc: "Late payment fee", sub: "Invoice STM-2026-0087", qty: "1", rate: "1,500.00", amount: "1,500.00" },
    ],
    subtotal: "18,420.00", tax: "0.00", total: "18,420.00",
    tags: ["Net 30", "Recurring", "Priority"],
    timeline: [
      { label: "Statement issued", date: "Jul 12, 2026", done: true },
      { label: "Viewed by client", date: "Jul 14, 2026", done: true },
      { label: "Payment due", date: "Aug 11, 2026", done: false },
    ],
  },
  {
    id: "STM-2026-0109", client: "Bellcastle & Row LLP", amount: 6250.00,
    status: "settled", issued: "Jul 3, 2026", due: "Aug 2, 2026",
    clientAddr: "9 Fenwick Court\nBoston, MA 02110",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "May 26 – Jun 25, 2026",
    items: [
      { desc: "Audit review", sub: "Fixed-fee engagement", qty: "1", rate: "5,000.00", amount: "5,000.00" },
      { desc: "Document notarization", sub: "12 documents @ $25", qty: "12", rate: "25.00", amount: "300.00" },
      { desc: "Courier & filing fees", sub: "State filings", qty: "1", rate: "950.00", amount: "950.00" },
    ],
    subtotal: "6,250.00", tax: "0.00", total: "6,250.00",
    tags: ["Net 30", "One-time"],
    timeline: [
      { label: "Statement issued", date: "Jul 3, 2026", done: true },
      { label: "Viewed by client", date: "Jul 5, 2026", done: true },
      { label: "Payment received", date: "Jul 19, 2026", done: true },
    ],
  },
  {
    id: "STM-2026-0102", client: "Pale Horse Studios", amount: 940.50,
    status: "draft", issued: "—", due: "—",
    clientAddr: "220 Wren Street\nSeattle, WA 98101",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "Jul 1 – Jul 31, 2026",
    items: [
      { desc: "Brand consultation", sub: "2 sessions", qty: "2", rate: "350.00", amount: "700.00" },
      { desc: "Print proofing", sub: "Sample run ×3", qty: "3", rate: "80.17", amount: "240.50" },
    ],
    subtotal: "940.50", tax: "0.00", total: "940.50",
    tags: ["Draft", "Awaiting approval"],
    timeline: [
      { label: "Draft created", date: "Jul 28, 2026", done: true },
      { label: "Awaiting internal approval", date: "—", done: false },
      { label: "Statement issued", date: "—", done: false },
    ],
  },
  {
    id: "STM-2026-0095", client: "Overton & Marsh", amount: 12030.00,
    status: "outstanding", issued: "Jun 28, 2026", due: "Jul 28, 2026",
    clientAddr: "1180 Cedarbrook Ln\nDenver, CO 80202",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "May 1 – May 31, 2026",
    items: [
      { desc: "Retainer — legal services", sub: "Monthly retainer", qty: "1", rate: "9,500.00", amount: "9,500.00" },
      { desc: "Contract review", sub: "3 contracts", qty: "3", rate: "843.33", amount: "2,530.00" },
    ],
    subtotal: "12,030.00", tax: "0.00", total: "12,030.00",
    tags: ["Net 30", "Retainer"],
    timeline: [
      { label: "Statement issued", date: "Jun 28, 2026", done: true },
      { label: "Viewed by client", date: "Jul 1, 2026", done: true },
      { label: "Payment due", date: "Jul 28, 2026", done: false },
    ],
  },
  {
    id: "STM-2026-0088", client: "Verity Home Goods", amount: 3182.75,
    status: "settled", issued: "Jun 14, 2026", due: "Jul 14, 2026",
    clientAddr: "77 Millbrook Ave\nRaleigh, NC 27601",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "May 1 – May 31, 2026",
    items: [
      { desc: "Inventory reconciliation", sub: "Warehouse B", qty: "1", rate: "1,800.00", amount: "1,800.00" },
      { desc: "Shipping cost recovery", sub: "14 shipments", qty: "14", rate: "98.77", amount: "1,382.75" },
    ],
    subtotal: "3,182.75", tax: "0.00", total: "3,182.75",
    tags: ["Net 30"],
    timeline: [
      { label: "Statement issued", date: "Jun 14, 2026", done: true },
      { label: "Payment received", date: "Jun 30, 2026", done: true },
    ],
  },
  {
    id: "STM-2026-0071", client: "Cinderfield Logistics", amount: 27510.00,
    status: "outstanding", issued: "Jun 2, 2026", due: "Jul 2, 2026",
    clientAddr: "500 Depot Row\nMemphis, TN 38103",
    ourAddr: "Ledgerly Financial Services\n120 Meridian Ave, Floor 3\nAustin, TX 78701",
    period: "Apr 1 – Apr 30, 2026",
    items: [
      { desc: "Freight coordination", sub: "38 routes", qty: "38", rate: "610.00", amount: "23,180.00" },
      { desc: "Fuel surcharge recovery", sub: "April average", qty: "1", rate: "4,330.00", amount: "4,330.00" },
    ],
    subtotal: "27,510.00", tax: "0.00", total: "27,510.00",
    tags: ["Net 30", "High priority"],
    timeline: [
      { label: "Statement issued", date: "Jun 2, 2026", done: true },
      { label: "Viewed by client", date: "Jun 4, 2026", done: true },
      { label: "Reminder sent", date: "Jul 3, 2026", done: true },
      { label: "Payment overdue", date: "Since Jul 2, 2026", done: false },
    ],
  },
];

let activeFilter = "all";
let activeId = STATEMENTS[0].id;

const fmtMoney = n => "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function statusLabel(s){
  return { outstanding: "Outstanding", settled: "Settled", draft: "Draft" }[s];
}

function matchesFilter(stmt){
  if (activeFilter === "all") return true;
  return stmt.status === activeFilter;
}

function matchesSearch(stmt, q){
  if (!q) return true;
  q = q.toLowerCase();
  return stmt.client.toLowerCase().includes(q) || stmt.id.toLowerCase().includes(q);
}

function renderList(){
  const q = document.getElementById("searchInput").value.trim();
  const list = document.getElementById("docList");
  const filtered = STATEMENTS.filter(s => matchesFilter(s) && matchesSearch(s, q));

  if (filtered.length === 0){
    list.innerHTML = `<div style="padding:32px 8px;text-align:center;color:#8B93AA;font-size:13px;">
      No statements match your search.
    </div>`;
    return;
  }

  list.innerHTML = filtered.map(s => `
    <button class="doc-card ${s.id === activeId ? 'is-selected' : ''}" data-id="${s.id}">
      <div class="doc-card-top">
        <span class="doc-card-name">${s.client}</span>
        <span class="doc-card-amount">${fmtMoney(s.amount)}</span>
      </div>
      <div class="doc-card-meta">
        <span class="doc-id">${s.id}</span>
        <span class="status-dot status-${s.status}">${statusLabel(s.status)}</span>
      </div>
    </button>
  `).join("");

  list.querySelectorAll(".doc-card").forEach(btn => {
    btn.addEventListener("click", () => {
      activeId = btn.dataset.id;
      renderList();
      renderPaper();
      renderDetail();
    });
  });
}

function renderPaper(){
  const s = STATEMENTS.find(x => x.id === activeId);
  const paper = document.getElementById("paper");
  document.getElementById("crumbActive").textContent = s.client;

  paper.innerHTML = `
    <div class="paper-inner">
      <div class="paper-stamp stamp-${s.status}">${statusLabel(s.status)}</div>
      <div class="paper-head">
        <div class="paper-brand">
          <div class="paper-brand-mark">L</div>
          <div>
            <div class="paper-brand-name">Ledgerly</div>
            <div class="paper-brand-sub">Financial Services</div>
          </div>
        </div>
        <div class="paper-title">
          <h2>Statement</h2>
          <div class="doc-number">${s.id}</div>
        </div>
      </div>

      <div class="paper-parties">
        <div>
          <div class="party-label">Billed to</div>
          <div class="party-name">${s.client}</div>
          <div class="party-detail">${s.clientAddr.replace(/\n/g,"<br>")}</div>
        </div>
        <div style="text-align:right">
          <div class="party-label">From</div>
          <div class="party-name">Ledgerly Financial Services</div>
          <div class="party-detail">${s.ourAddr.split("\n").slice(1).join("<br>")}</div>
        </div>
      </div>

      <div class="paper-facts">
        <div>
          <div class="fact-label">Statement period</div>
          <div class="fact-value" style="font-size:12.5px">${s.period}</div>
        </div>
        <div>
          <div class="fact-label">Issued</div>
          <div class="fact-value">${s.issued}</div>
        </div>
        <div>
          <div class="fact-label">Due</div>
          <div class="fact-value">${s.due}</div>
        </div>
      </div>

      <table class="paper-table">
        <thead>
          <tr>
            <th>Description</th>
            <th class="num">Qty</th>
            <th class="num">Rate</th>
            <th class="num">Amount</th>
          </tr>
        </thead>
        <tbody>
          ${s.items.map(it => `
            <tr>
              <td>
                <div class="line-desc">${it.desc}</div>
                <div class="line-sub">${it.sub}</div>
              </td>
              <td class="num">${it.qty}</td>
              <td class="num">${it.rate}</td>
              <td class="num">$${it.amount}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>

      <div class="paper-totals">
        <div class="totals-row"><span>Subtotal</span><span class="num">$${s.subtotal}</span></div>
        <div class="totals-row"><span>Tax</span><span class="num">$${s.tax}</span></div>
        <div class="totals-row grand"><span>Total due</span><span class="num">$${s.total}</span></div>
      </div>

      <div class="paper-foot">
        Payment is due within 30 days of the issue date. For questions about this statement,
        reply to this document or contact billing@ledgerly.example. Thank you for your business.
      </div>
    </div>
  `;
}

function renderDetail(){
  const s = STATEMENTS.find(x => x.id === activeId);
  const rail = document.getElementById("detailRail");

  rail.innerHTML = `
    <div class="detail-block">
      <div class="detail-heading">Status</div>
      <div class="detail-status ${s.status}">${statusLabel(s.status)}</div>
    </div>

    <div class="detail-block">
      <div class="detail-heading">Timeline</div>
      <div class="timeline">
        ${s.timeline.map(t => `
          <div class="timeline-item ${t.done ? '' : 'is-pending'}">
            <div class="timeline-dot"></div>
            <div>
              <div class="timeline-label">${t.label}</div>
              <div class="timeline-date">${t.date}</div>
            </div>
          </div>
        `).join("")}
      </div>
    </div>

    <div class="detail-block">
      <div class="detail-heading">Details</div>
      <dl class="meta-list">
        <div class="meta-row"><dt>Statement ID</dt><dd>${s.id}</dd></div>
        <div class="meta-row"><dt>Client</dt><dd>${s.client}</dd></div>
        <div class="meta-row"><dt>Amount</dt><dd>${fmtMoney(s.amount)}</dd></div>
        <div class="meta-row"><dt>Period</dt><dd>${s.period}</dd></div>
      </dl>
    </div>

    <div class="detail-block">
      <div class="detail-heading">Tags</div>
      <div class="tag-list">
        ${s.tags.map(t => `<span class="tag">${t}</span>`).join("")}
      </div>
    </div>
  `;
}

function renderFilterCounts(){
  document.querySelector('.chip[data-filter="all"] .count').textContent = STATEMENTS.length;
}

// ---- events ----
document.getElementById("searchInput").addEventListener("input", renderList);

document.getElementById("filterRow").addEventListener("click", (e) => {
  const chip = e.target.closest(".chip");
  if (!chip) return;
  document.querySelectorAll(".chip").forEach(c => c.classList.remove("is-active"));
  chip.classList.add("is-active");
  activeFilter = chip.dataset.filter;
  renderList();
});

document.getElementById("btnPrint").addEventListener("click", () => window.print());
document.getElementById("btnDownload").addEventListener("click", () => window.print());
document.getElementById("btnShare").addEventListener("click", () => {
  const s = STATEMENTS.find(x => x.id === activeId);
  navigator.clipboard?.writeText(`${location.href}?id=${s.id}`).catch(()=>{});
});

// ---- init ----
renderFilterCounts();
renderList();
renderPaper();
renderDetail();
