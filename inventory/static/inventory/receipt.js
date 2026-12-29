// Shows line totals and the grand total while typing. The server computes the
// amounts that are stored; this is only a preview.
document.addEventListener("DOMContentLoaded", () => {
  const group = document.getElementById("items-group");
  if (!group || !group.querySelector("input[name$='-unit_cost']")) return;

  const money = (amount) => amount.toLocaleString("vi-VN") + "đ";
  const footer = document.createElement("p");
  footer.style.cssText = "text-align:right;font-size:1.25rem;font-weight:bold;padding:10px";
  footer.setAttribute("role", "status");
  group.after(footer);

  const refresh = () => {
    let total = 0;
    for (const row of group.querySelectorAll("tr.form-row:not(.empty-form)")) {
      const value = (name) => Number(row.querySelector(`input[name$='-${name}']`)?.value) || 0;
      const amount = value("quantity") * value("unit_cost");
      const cell = row.querySelector("td.field-line_total p");
      if (cell) cell.textContent = amount ? money(amount) : "-";
      total += amount;
    }
    footer.textContent = "Tổng cộng: " + money(total);
  };
  group.addEventListener("input", refresh);
  document.addEventListener("formset:added", refresh);
  document.addEventListener("formset:removed", refresh);
  refresh();
});
