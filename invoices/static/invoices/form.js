"use strict";
{
  const form = document.getElementById("invoice-form");
  const lines = document.getElementById("lines");
  const template = document.getElementById("line-template");
  const products = JSON.parse(document.getElementById("products").textContent);
  const input = (row, name) => row.querySelector(`[name="line_${name}"]`);

  function addLine(values = {}) {
    const row = template.content.firstElementChild.cloneNode(true);
    for (const [name, value] of Object.entries(values)) input(row, name).value = value;
    lines.append(row);
    return row;
  }

  document.getElementById("add-line").addEventListener("click", () => {
    input(addLine(), "description").focus();
  });

  document.getElementById("add-product").addEventListener("click", () => {
    const product = products[document.getElementById("product").value];
    if (!product) return;
    // Shop prices contain VAT, so without the tick the tax is taken out first.
    let price = product.price;
    if (!form.elements.includes_vat.checked) {
      price = product.vat === "" ? "" : Math.round((price * 100) / (100 + Number(product.vat)));
    }
    const first = lines.querySelector(".line");
    const isBlank = first && !input(first, "description").value && !input(first, "input_price").value;
    if (isBlank && lines.children.length === 1) first.remove();
    addLine({
      variant_id: product.id,
      description: product.name,
      input_price: price === "" ? "" : price.toLocaleString("vi-VN"),
      vat_rate: product.vat.replace(".", ","),
    });
    refresh();
  });

  lines.addEventListener("click", (event) => {
    if (event.target.closest(".remove")) {
      event.target.closest(".line").remove();
      refresh();
    }
  });

  // The server does the arithmetic, so the form and the saved invoice always agree.
  let latest = 0;
  async function refresh() {
    const request = ++latest;
    const rows = [...lines.children].filter(
      (row) => input(row, "description").value.trim() || input(row, "input_price").value.trim()
    );
    const error = document.getElementById("amounts-error");
    let result;
    try {
      const body = new FormData(form);
      body.delete("buyer_image");
      body.delete("seller_image");
      const response = await fetch(form.dataset.amountsUrl, { method: "POST", body });
      if (!response.ok) throw new Error(response.status);
      result = await response.json();
    } catch {
      result = { error: "Chưa tính được số tiền, hãy thử lại." };
    }
    if (request !== latest) return;
    error.textContent = result.error || "";
    if (result.error) return;
    for (const cell of lines.querySelectorAll("[data-out]")) cell.textContent = "";
    rows.forEach((row, index) => {
      if (!result.rows[index]) return;
      for (const cell of row.querySelectorAll("[data-out]")) {
        cell.textContent = result.rows[index][cell.dataset.out];
      }
    });
    for (const cell of document.querySelectorAll("[data-total]")) {
      cell.textContent = `${result[cell.dataset.total]}đ`;
    }
  }

  let timer;
  form.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(refresh, 300);
  });
  refresh();

  form.addEventListener("submit", (event) => {
    if (!event.submitter?.hasAttribute("data-save")) return;
    // A second click must not create a second draft.
    if (form.dataset.sent) event.preventDefault();
    form.dataset.sent = "yes";
  });
  window.addEventListener("pageshow", () => delete form.dataset.sent);

  for (const box of document.querySelectorAll(".signature")) setUpSignature(box);

  function setUpSignature(box) {
    const canvas = box.querySelector("canvas");
    const value = box.querySelector("input[type=hidden]");
    const pen = canvas.getContext("2d");
    let drawing = false;
    // A saved signature is shown as it is; "Ký lại" opens a blank pad.
    let locked = Boolean(value.value);
    if (locked) {
      const image = new Image();
      image.onload = () => {
        if (!locked) return;
        const scale = Math.min(canvas.width / image.width, canvas.height / image.height, 1);
        const [width, height] = [image.width * scale, image.height * scale];
        pen.drawImage(image, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height);
      };
      image.src = value.value;
    }

    const point = (event) => {
      const area = canvas.getBoundingClientRect();
      return [
        ((event.clientX - area.left) * canvas.width) / area.width,
        ((event.clientY - area.top) * canvas.height) / area.height,
      ];
    };
    const clear = () => {
      pen.clearRect(0, 0, canvas.width, canvas.height);
      value.value = "";
      locked = false;
    };
    const stop = () => {
      if (!drawing) return;
      drawing = false;
      value.value = canvas.toDataURL("image/png");
    };

    canvas.addEventListener("pointerdown", (event) => {
      if (locked || event.button !== 0) return;
      event.preventDefault();
      canvas.setPointerCapture(event.pointerId);
      drawing = true;
      Object.assign(pen, { lineWidth: 4, lineCap: "round", lineJoin: "round", strokeStyle: "#03226b" });
      pen.beginPath();
      pen.moveTo(...point(event));
      pen.lineTo(...point(event));
      pen.stroke();
    });
    canvas.addEventListener("pointermove", (event) => {
      if (!drawing) return;
      pen.lineTo(...point(event));
      pen.stroke();
    });
    canvas.addEventListener("pointerup", stop);
    canvas.addEventListener("pointercancel", stop);
    box.querySelector("[data-clear]").addEventListener("click", clear);
    box.querySelector("[data-redo]").addEventListener("click", () => {
      clear();
      canvas.scrollIntoView({ block: "center" });
    });
  }
}
