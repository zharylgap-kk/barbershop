(() => {
  const form = document.querySelector("[data-availability]");
  if (!form) return;
  const slots = document.getElementById("slots");
  const summary = document.getElementById("summary");
  const master = form.elements.master, day = form.elements.day, clock = form.elements.time;
  let generation = 0;
  async function refresh() {
    const token = ++generation;
    const services = [...form.querySelectorAll('[name="services"]:checked')].map(x => x.value);
    slots.replaceChildren();
    if (!services.length || !master.value || !day.value) {
      summary.textContent = "Выберите услуги, мастера и дату.";
      return;
    }
    const params = new URLSearchParams({master: master.value, day: day.value});
    services.forEach(s => params.append("services", s));
    summary.textContent = "Проверяем расписание…";
    try {
      const response = await fetch(form.dataset.availability + "?" + params);
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (token !== generation) return;
      if (!data.slots.includes(clock.value)) clock.value = "";
      summary.textContent = new Intl.NumberFormat("ru-RU").format(Number(data.total)) + " ₸ · " + data.minutes + " мин";
      if (!data.slots.length) { slots.textContent = "Свободного времени на эту дату нет."; return; }
      data.slots.forEach(t => {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = t; b.setAttribute("aria-pressed", String(clock.value === t));
        b.onclick = () => {
          clock.value = t;
          slots.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
        };
        slots.append(b);
      });
    } catch {
      if (token === generation) summary.textContent = "Не удалось загрузить расписание. Обновите страницу.";
    }
  }
  form.addEventListener("change", e => {
    if (e.target === master || e.target === day || e.target.name === "services") {
      clock.value = ""; refresh();
    }
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  setInterval(() => { if (!document.hidden) refresh(); }, 30000);
  refresh();
})();
