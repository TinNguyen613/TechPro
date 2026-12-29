"use strict";
{
  const form = document.getElementById("price-form");
  const body = document.getElementById("rows");
  const picker = document.getElementById("product");
  const notice = document.getElementById("notice");
  const template = document.getElementById("row-template");
  const products = JSON.parse(document.getElementById("products").textContent);
  const limits = form.dataset;
  const field = (row, name) => row.querySelector(`[name="row_${name}"]`);
  const show = (number) => number.toLocaleString("vi-VN");
  const rows = () => [...body.children];

  // Whole numbers only: percents are read as hundredths, so no float is involved.
  const readMoney = (text) => {
    const digits = text.replace(/[.\sđ]/g, "");
    return /^\d{1,11}$/.test(digits) ? Number(digits) : null;
  };
  const readPercent = (text) => {
    const match = /^(\d{1,3})(?:[.,](\d{1,2}))?%?$/.exec(text.trim());
    return match ? Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0")) : null;
  };
  const defaultMarkup = (cost) => {
    if (cost < Number(limits.lowLimit)) return limits.low;
    return cost <= Number(limits.highLimit) ? limits.middle : limits.high;
  };

  // Same rule as pricing/markup.py, which decides what is really saved.
  function recalculate() {
    let grand = 0;
    for (const row of rows()) {
      const cost = readMoney(field(row, "cost_price").value);
      const markup = field(row, "markup_percent");
      markup.placeholder = cost ? `${defaultMarkup(cost).replace(".", ",")}` : "";
      const percent = readPercent(markup.value || (cost ? defaultMarkup(cost) : ""));
      const quantity = readMoney(field(row, "quantity").value);
      const price = cost && percent !== null ? Math.round((cost * (10000 + percent)) / 10000) : null;
      const amount = price !== null && quantity ? price * quantity : null;
      row.querySelector(".price").textContent = price === null ? "-" : show(price);
      row.querySelector(".amount").textContent = amount === null ? "-" : show(amount);
      grand += amount || 0;
    }
    document.getElementById("grand").textContent = `${show(grand)}đ`;
  }

  let dirty = Boolean(body.querySelector(".text-red-700:not(.remove)"));
  function changed() {
    dirty = true;
    document.getElementById("dirty").hidden = false;
    recalculate();
  }

  function fillPicker() {
    const used = new Set(rows().map((row) => field(row, "variant").value));
    const options = products
      .filter((product) => !used.has(String(product.id)))
      .map((product) => new Option(`${product.name} - ${product.sku}`, product.id));
    picker.replaceChildren(new Option("Chọn sản phẩm", ""), ...options);
  }

  document.getElementById("add").addEventListener("click", () => {
    const product = products.find((item) => String(item.id) === picker.value);
    if (!product) return;
    const row = template.content.firstElementChild.cloneNode(true);
    row.dataset.category = product.category;
    field(row, "variant").value = product.id;
    const box = row.querySelector("[name=selected]");
    box.value = product.id;
    box.setAttribute("aria-label", `Chọn ${product.name}`);
    for (const name of ["name", "sku", "category"]) {
      row.querySelector(`.${name}`).textContent = product[name];
    }
    body.prepend(row);
    fillPicker();
    changed();
    field(row, "cost_price").focus();
  });

  body.addEventListener("click", (event) => {
    if (!event.target.closest(".remove")) return;
    event.target.closest(".row").remove();
    fillPicker();
    changed();
  });
  body.addEventListener("input", (event) => {
    if (event.target.name !== "selected") changed();
  });
  document.getElementById("select-all").addEventListener("change", (event) => {
    for (const box of body.querySelectorAll("[name=selected]")) box.checked = event.target.checked;
  });
  document.getElementById("recalculate").addEventListener("click", () => {
    recalculate();
    notice.textContent = "Đã tính lại giá bán và thành tiền.";
  });

  const markup = document.getElementById("bulk-markup");
  const custom = document.getElementById("bulk-custom");
  markup.addEventListener("change", () => { custom.hidden = markup.value !== "custom"; });
  document.getElementById("bulk-apply").addEventListener("click", () => {
    const value = markup.value === "custom" ? custom.querySelector("input").value.trim() : markup.value;
    const percent = value === "" && markup.value === "" ? 0 : readPercent(value);
    if (percent === null || percent > 50000) {
      notice.textContent = "Tỷ lệ phải từ 0 đến 500%.";
      return;
    }
    const scope = document.getElementById("bulk-scope").value;
    const targets = rows().filter((row) => {
      if (scope === "all") return true;
      if (scope === "selected") return row.querySelector("[name=selected]").checked;
      return row.dataset.category === scope.slice("category:".length);
    });
    for (const row of targets) field(row, "markup_percent").value = value;
    if (targets.length) changed();
    notice.textContent = targets.length
      ? `Đã đổi tỷ lệ của ${targets.length} dòng. Bấm Lưu bảng giá để giữ lại.`
      : "Chưa có dòng nào được chọn.";
  });

  const selected = () => [...body.querySelectorAll("[name=selected]:checked")].map((box) => box.value);
  document.getElementById("invoice").addEventListener("click", () => {
    if (dirty) notice.textContent = "Hãy lưu bảng giá trước khi lập hóa đơn.";
    else if (!selected().length) notice.textContent = "Chưa có dòng nào được chọn.";
    else location.href = `${limits.invoiceUrl}?bang-gia=${selected().join(",")}`;
  });

  form.addEventListener("submit", (event) => {
    if (event.submitter?.name === "publish") {
      const count = selected().length;
      const question = `Đổi giá bán trên web của ${count} sản phẩm đã chọn? Giá trên web gồm cả VAT.`;
      if (!count) notice.textContent = "Chưa có dòng nào được chọn.";
      if (!count || !confirm(question)) {
        event.preventDefault();
        return;
      }
    }
    dirty = false;
  });
  window.addEventListener("beforeunload", (event) => { if (dirty) event.preventDefault(); });

  document.getElementById("dirty").hidden = !dirty;
  fillPicker();
  recalculate();
}
