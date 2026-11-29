// Генератор презентации для защиты.  Цифры — из deck_numbers.json (python presentation/deck_numbers.py).
// Запуск: NODE_PATH=<node_modules> node presentation/build_deck.js
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const N = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_numbers.json"), "utf8"));
const OUT = path.join(__dirname, "ilfa_pitch.pptx");
const APPLY_THEME = process.env.APPLY_THEME;

const THEME = {
  name: "Ilfa Care",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "17302E", lt1: "FFFFFF", dk2: "0B4F4A", lt2: "EAF4F2",
    accent1: "0E7C70", accent2: "F2A65A", accent3: "E4572E", accent4: "5B8C85",
    accent5: "9CC9C1", accent6: "2D3E50", hlink: "0E7C70", folHlink: "5B8C85",
  },
};
const H = THEME.colors;
const GRID = "D9E6E3";
const MUTED = "5F7472";

const fmt = (x, d = 0) => Number(x).toLocaleString("ru-RU", { minimumFractionDigits: d, maximumFractionDigits: d }).replace(/ /g, " ");
const mln = (x, d = 1) => fmt(x / 1e6, d) + " млн ₽";

async function icon(Comp, color = "#FFFFFF") {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color, size: 256 }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "Ильфа — маркетинг, который помнит каждого пациента";
  pres.author = "Команда хакатона";
  const C = pres.SchemeColor;

  // ---------- макеты
  pres.defineSlideMaster({
    title: "TITLE_DARK",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 11.7, h: 1.7, fontSize: 44, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.1, w: 11.7, h: 1.4, fontSize: 20, color: C.accent5, valign: "top", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 32, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "Ильфа · маркетинг, который помнит каждого пациента", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: MUTED, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: MUTED, align: "right" },
  });

  const add = (section, master = "CONTENT") => pres.addSlide({ masterName: master, sectionTitle: section });
  const T = (s, text) => s.addText(text, { placeholder: "title" });
  const txt = (s, text, o) => s.addText(text, { isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top", ...o });
  const card = (s, x, y, w, h, fill = C.background2, name = "card") =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { type: "none" }, rectRadius: 0.12, objectName: name });
  const circleIcon = async (s, Comp, x, y, d = 0.6, fill = C.accent1) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: "icon-bg" });
    s.addImage({ data: await icon(Comp), x: x + d * 0.22, y: y + d * 0.22, w: d * 0.56, h: d * 0.56, objectName: "icon" });
  };
  const stat = (s, x, y, w, big, label, color = C.accent1) => {
    txt(s, big, { x, y, w, h: 0.9, fontSize: 40, bold: true, color, valign: "bottom" });
    txt(s, label, { x, y: y + 0.95, w, h: 0.8, fontSize: 14, color: C.text1 });
  };
  const chartText = { catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt", catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
    dataLabelFontSize: 11, dataLabelColor: H.dk1, legendFontSize: 11, legendColor: MUTED };

  const ret90 = N.ret90, totB = N.tot_base, totC = N.tot_cons;
  const onePct = (N.ltv[0][1] / 1918) * 100;
  const top7share = N.ltv[3][4] / N.ltv.reduce((a, r) => a + r[4], 0) * 100;

  // ================= 1. Титул
  pres.addSection({ title: "Вступление" });
  let s = add("Вступление", "TITLE_DARK");
  T(s, "Маркетинг, который помнит каждого пациента");
  s.addText("Сеть стоматологических клиник «Ильфа» · из 8 652 карточек визитов — в сервис персональных напоминаний с понятной экономикой", { placeholder: "body" });
  await circleIcon(s, fa.FaTooth, 0.8, 1.0, 0.9, C.accent1);

  // ================= 2. Проблема
  s = add("Вступление");
  T(s, "Проблема: клиника не знает, кто и почему не вернулся");
  stat(s, 0.6, 1.5, 3.8, "8 652", "карточек визитов в .xls — у МИС нет API, база в облаке подрядчика");
  stat(s, 4.75, 1.5, 3.8, fmt(onePct, 0) + "%", "пациентов пришли за год всего один раз", C.accent3);
  stat(s, 8.9, 1.5, 3.8, fmt(100 - ret90.доля * 100, 0) + "%", `не вернулись в течение 90 дней после первого визита (${fmt(ret90.когорта - ret90.вернулись)} из ${fmt(ret90.когорта)})`, C.accent3);
  card(s, 0.6, 4.0, 12.1, 2.6);
  await circleIcon(s, fa.FaEnvelopeOpenText, 0.95, 4.35, 0.6, C.accent3);
  txt(s, "Сейчас", { x: 1.8, y: 4.35, w: 4.5, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  txt(s, [
    { text: "Одинаковые рассылки для всех — низкий отклик", options: { bullet: true, breakLine: true } },
    { text: "Не видно, у кого не завершено лечение или кому пора на гигиену", options: { bullet: true, breakLine: true } },
    { text: "Аналитика вручную по выгрузкам", options: { bullet: true } },
  ], { x: 1.8, y: 4.85, w: 4.7, h: 1.6, fontSize: 15, paraSpaceAfter: 6 });
  await circleIcon(s, fa.FaHeartbeat, 6.95, 4.35, 0.6, C.accent1);
  txt(s, "Цель", { x: 7.8, y: 4.35, w: 4.5, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  txt(s, [
    { text: "Знать историю лечения каждого пациента", options: { bullet: true, breakLine: true } },
    { text: "Писать по клиническому поводу — как забота, а не реклама", options: { bullet: true, breakLine: true } },
    { text: "Считать, сколько денег приносит каждое напоминание", options: { bullet: true } },
  ], { x: 7.8, y: 4.85, w: 4.7, h: 1.6, fontSize: 15, paraSpaceAfter: 6 });

  // ================= 3. Команда
  s = add("Вступление");
  T(s, "Команда и роли");
  const team = [
    [fa.FaUserTie, "[ФИО руководителя]", "Руководитель проекта", "Постановка задачи, проверка расчётов, MVP-сервис, презентация, репозиторий"],
    [fa.FaCode, "Калиткин Даниил", "Разработчик", "Парсинг архива .xls, единая модель данных «Пациенты — Визиты — Услуги», справочник категорий"],
    [fa.FaChartBar, "Родников Андрей", "Аналитик", "LTV, возвраты, сезонность, экономика услуг, сегментация пациентов"],
    [fa.FaCalculator, "Черепанцев Александр", "Аналитик", "Выбор пилота, сценарии, окупаемость и дизайн A/B-теста"],
  ];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.1;
    card(s, x, 1.6, 2.85, 4.6);
    await circleIcon(s, team[i][0], x + 0.3, 1.9, 0.8, i === 0 ? C.accent2 : C.accent1);
    txt(s, team[i][1], { x: x + 0.3, y: 2.95, w: 2.35, h: 0.8, fontSize: 18, bold: true, color: C.text2 });
    txt(s, team[i][2], { x: x + 0.3, y: 3.75, w: 2.35, h: 0.4, fontSize: 14, bold: true, color: C.accent1 });
    txt(s, team[i][3], { x: x + 0.3, y: 4.25, w: 2.35, h: 1.8, fontSize: 13, color: C.text1 });
  }
  txt(s, "Роли распределили на первом этапе: данные → аналитика → бизнес-модель → продукт", { x: 0.6, y: 6.45, w: 12.1, h: 0.35, fontSize: 12, color: MUTED, italic: true });

  // ================= 4. Данные
  pres.addSection({ title: "Данные и аналитика" });
  s = add("Данные и аналитика");
  T(s, "8 652 файла → единая история каждого пациента");
  const steps = [
    [fa.FaFileExcel, "Архив .xls", "8 652 карточки\nодин формат"],
    [fa.FaCogs, "Парсинг и очистка", "шапка + позиции,\nнормализация ФИО врачей"],
    [fa.FaTags, "Справочник услуг", "424 наименования →\n10 направлений + товары"],
    [fa.FaUserFriends, "Профиль пациента", "1 918 пациентов,\n12 669 позиций"],
  ];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.15;
    card(s, x, 1.55, 2.75, 2.3);
    await circleIcon(s, steps[i][0], x + 0.25, 1.8, 0.6);
    txt(s, steps[i][1], { x: x + 0.25, y: 2.5, w: 2.3, h: 0.45, fontSize: 17, bold: true, color: C.text2 });
    txt(s, steps[i][2], { x: x + 0.25, y: 2.95, w: 2.3, h: 0.8, fontSize: 13 });
    if (i < 3) s.addShape(pres.shapes.CHEVRON, { x: x + 2.82, y: 2.55, w: 0.25, h: 0.35, fill: { color: C.accent5 }, line: { type: "none" }, objectName: "arrow" });
  }
  txt(s, "Качество данных и сверка", { x: 0.6, y: 4.2, w: 6, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  s.addTable([
    [{ text: "Проверка", options: { bold: true, color: H.lt1, fill: { color: H.dk2 } } }, { text: "Результат", options: { bold: true, color: H.lt1, fill: { color: H.dk2 } } }],
    ["Визиты / пациенты / позиции — сверка с ручной выгрузкой аналитиков", "100% совпадение, суммы до копейки"],
    ["Карточки без позиций (запись, отмена, комментарий)", fmt(N.empty_cards) + " — учитываются как визит"],
    ["Позиции без наименования", "2 — в журнале замечаний"],
    ["Телефон / отчество в обезличенной выгрузке", "пусто → контакт сопоставляется в МИС"],
  ], { x: 0.6, y: 4.7, w: 12.1, colW: [7.6, 4.5], fontSize: 13, color: H.dk1, border: { type: "solid", pt: 0.5, color: GRID }, rowH: 0.36, fontFace: THEME.bodyFontFace, objectName: "dq-table" });

  // ================= 5. Экономика направлений
  s = add("Данные и аналитика");
  T(s, "Ортодонтия и терапия дают почти половину выручки");
  const cats = N.cat.slice(0, 8).reverse();
  s.addChart(pres.charts.BAR, [{ name: "Выручка, млн ₽", labels: cats.map(r => r[0]), values: cats.map(r => r[1]) }], {
    x: 0.5, y: 1.4, w: 7.9, h: 5.4, barDir: "bar", chartColors: [H.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", valGridLine: { color: GRID, size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Выручка за услуги по направлениям, млн ₽ (окт 2025 — сен 2026)", titleFontSize: 13, titleColor: H.dk2, valAxisHidden: true, ...chartText,
  });
  card(s, 8.8, 1.5, 3.9, 5.2);
  stat(s, 9.1, 1.7, 3.4, "128,7 млн ₽", "выручка за услуги за год");
  txt(s, [
    { text: `Ортодонтия — ${fmt(N.cat[0][2], 1)}% выручки, крупнейшее направление`, options: { bullet: true, breakLine: true } },
    { text: "Топ-услуга — лечение глубокого кариеса под увеличением (4,6 млн ₽)", options: { bullet: true, breakLine: true } },
    { text: "Гигиена — лишь 7%, но это «вход» в клинику и самый частый повод вернуться", options: { bullet: true } },
  ], { x: 9.1, y: 3.6, w: 3.4, h: 3.0, fontSize: 14, paraSpaceAfter: 8 });

  // ================= 6. Сезонность
  s = add("Данные и аналитика");
  T(s, "Выручка растёт, а приток новых пациентов снизился");
  const mlab = N.monthly.map(r => r[0]);
  s.addChart([
    { type: pres.charts.BAR, data: [{ name: "Выручка, млн ₽", labels: mlab, values: N.monthly.map(r => r[1]) }], options: { chartColors: [H.accent5], barGapWidthPct: 40 } },
    { type: pres.charts.LINE, data: [{ name: "Визиты", labels: mlab, values: N.monthly.map(r => r[2]) }, { name: "Новые пациенты", labels: mlab, values: N.monthly.map(r => r[3]) }],
      options: { chartColors: [H.dk2, H.accent3], lineSize: 2.5, lineDataSymbol: "circle", lineDataSymbolSize: 6, secondaryValAxis: true, secondaryCatAxis: true } },
  ], {
    x: 0.5, y: 1.4, w: 8.4, h: 5.4, showLegend: true, legendPos: "b", ...chartText,
    valAxes: [{ showValAxisTitle: true, valAxisTitle: "млн ₽", valAxisTitleFontSize: 11, valAxisTitleColor: MUTED, valGridLine: { color: GRID, size: 0.5 } },
              { showValAxisTitle: true, valAxisTitle: "человек / визитов", valAxisTitleFontSize: 11, valAxisTitleColor: MUTED, valGridLine: { style: "none" } }],
    catAxes: [{ catAxisTitle: "" }, { catAxisHidden: true }],
  });
  card(s, 9.2, 1.5, 3.5, 5.2);
  txt(s, [
    { text: "Выручка: 7,8 → 11,7 млн ₽/мес", options: { bold: true, breakLine: true } },
    { text: "Пики — февраль и май (11,9 млн ₽), в мае 874 визита", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Новые пациенты: ~130 в месяц", options: { bold: true, breakLine: true } },
    { text: "Рост идёт за счёт уже пришедших пациентов → удержание важнее привлечения", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Ограничение: один год данных, октябрь завышен (первый видимый визит «старых» пациентов)", options: { color: MUTED, fontSize: 12 } },
  ], { x: 9.45, y: 1.75, w: 3.05, h: 4.8, fontSize: 14 });

  // ================= 7. LTV
  s = add("Данные и аналитика");
  T(s, "Каждый новый визит многократно повышает LTV");
  s.addChart(pres.charts.BAR, [
    { name: "Средний LTV, тыс. ₽", labels: N.ltv.map(r => r[0] + " визит(а)"), values: N.ltv.map(r => Math.round(r[2] / 100) / 10) },
    { name: "Медианный LTV, тыс. ₽", labels: N.ltv.map(r => r[0] + " визит(а)"), values: N.ltv.map(r => Math.round(r[3] / 100) / 10) },
  ], {
    x: 0.5, y: 1.4, w: 7.6, h: 5.4, barDir: "col", barGrouping: "clustered", chartColors: [H.dk2, H.accent5], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0", valGridLine: { color: GRID, size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", valAxisHidden: true,
    showTitle: true, title: "Годовой LTV по числу визитов, тыс. ₽", titleFontSize: 13, titleColor: H.dk2, ...chartText,
  });
  stat(s, 8.6, 1.5, 4.1, "67 078 ₽", "средний LTV за год (медиана 15 000 ₽)");
  stat(s, 8.6, 3.3, 4.1, fmt(top7share, 0) + "%", `выручки дают ${N.ltv[3][1]} пациентов с 7+ визитами`, C.accent2);
  txt(s, "Переход «1 визит → 2–3 визита» — это +19 тыс. ₽ среднего LTV. Это корреляция, а не обещание: эффект проверяем пилотом.",
    { x: 8.6, y: 5.3, w: 4.1, h: 1.3, fontSize: 13, color: MUTED, italic: true });

  // ================= 8. Сегменты
  s = add("Данные и аналитика");
  T(s, "Сегменты: кого возвращать в первую очередь");
  const segs = [
    ["320", "Регулярные с высокими расходами", "≥3 месяцев с визитами, LTV ≥ 71 688 ₽ (P75), были ≤ 90 дн. назад", "Удерживать: приоритетная запись, контроль", C.accent1],
    ["570", "Один визит и долгая пауза", "Одна карточка, прошло ≥ 90 дней", "Возвращать: повод по первой услуге", C.accent2],
    ["11", "Возможно незавершённое лечение", "Временная пломба / 1–2 этап эндо без завершения, пауза ≥ 90 дн.", "Звонок администратора сразу", C.accent3],
  ];
  for (let i = 0; i < 3; i++) {
    const y = 1.45 + i * 1.3;
    card(s, 0.6, y, 7.2, 1.15);
    txt(s, segs[i][0], { x: 0.85, y: y + 0.12, w: 1.3, h: 0.9, fontSize: 36, bold: true, color: segs[i][4], valign: "middle" });
    txt(s, segs[i][1], { x: 2.2, y: y + 0.1, w: 5.4, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
    txt(s, segs[i][2] + " · " + segs[i][3], { x: 2.2, y: y + 0.5, w: 5.4, h: 0.6, fontSize: 12 });
  }
  txt(s, "Плюс жизненный цикл для всей базы:", { x: 0.6, y: 5.45, w: 7.2, h: 0.35, fontSize: 14, bold: true, color: C.text2 });
  txt(s, `Под угрозой ухода (90–179 дн.) — ${N.status["Под угрозой ухода"]} пациентов, ${mln(N.risk[1][2])} годовой выручки. Ушедшие (180+ дн.) — ${N.status["Ушедший (180+ дн.)"]}, ${mln(N.risk[2][2])}.`,
    { x: 0.6, y: 5.85, w: 7.2, h: 0.9, fontSize: 14 });
  const st = N.risk.map(r => [r[0], r[1]]);
  s.addChart(pres.charts.DOUGHNUT, [{ name: "Пациенты", labels: st.map(r => r[0]), values: st.map(r => r[1]) }], {
    x: 8.1, y: 1.4, w: 4.7, h: 5.4, holeSize: 55, chartColors: [H.accent1, H.accent2, H.accent3, H.accent5, H.accent6], showLegend: true, legendPos: "b",
    showValue: true, showPercent: false, showTitle: true, title: "Статусы пациентов", titleFontSize: 13, titleColor: H.dk2, ...chartText, dataLabelColor: "FFFFFF",
  });

  // ================= 9. Концепция
  pres.addSection({ title: "Решение" });
  s = add("Решение");
  T(s, "Решение: 12 клинических поводов вместо одной рассылки");
  const flow = [[fa.FaHistory, "Событие в истории", "имплант, удаление, временная пломба, гигиена…"], [fa.FaCalendarCheck, "Срок", "через 14 дней, 3 или 6 месяцев — по клинике"],
    [fa.FaUserCheck, "Профиль и тон", "ребёнок, тревожный пациент, VIP, ортодонтия"], [fa.FaPaperPlane, "Канал и текст", "звонок администратора или сообщение"]];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.1;
    await circleIcon(s, flow[i][0], x, 1.45, 0.55);
    txt(s, flow[i][1], { x: x + 0.7, y: 1.45, w: 2.2, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
    txt(s, flow[i][2], { x: x + 0.7, y: 1.8, w: 2.3, h: 0.6, fontSize: 12, color: MUTED });
  }
  const due = N.due_by;
  const hdr = (t) => ({ text: t, options: { bold: true, color: H.lt1, fill: { color: H.dk2 } } });
  const trig = [
    ["1", "Незавершённое лечение", "временная пломба / этап эндо → +14 дн.", "Звонок", due["Незавершённое лечение"]],
    ["2", "Ценный пациент пропал", "LTV ≥ P75, пауза ≥ 90 дн.", "Звонок", due["Ценный пациент пропал"]],
    ["3", "Пропущена ортокоррекция", "пауза ≥ 60 дн. в активном лечении", "Звонок", due["Пропущена ортодонтическая коррекция"]],
    ["4", "Восстановление после удаления", "удалён зуб, нет импланта → +3 мес.", "Сообщение + звонок", due["Восстановление после удаления"]],
    ["5", "Защита зуба после каналов", "нет коронки/вкладки → +1 мес.", "Сообщение", due["Защита зуба после лечения каналов"]],
    ["6", "План лечения не начат", "только консультация/КТ → сверка в МИС", "Сообщение", due["План лечения не начат"]],
    ["7–9", "Имплант / гигиена / «только гигиена → кариес»", "+6 мес. (дети 4, брекеты 3)", "Сообщение", due["Уход за имплантом"] + due["Плановая профгигиена"] + due["Гигиена + проверка на кариес"]],
    ["10–12", "Детский осмотр / ретенция / плановый осмотр", "+4 мес. / +6 мес. / +6 мес.", "Сообщение", due["Детский профосмотр"] + due["Контроль ретенции после брекетов"] + due["Плановый осмотр"]],
  ];
  s.addTable([[hdr("№"), hdr("Повод (по приоритету)"), hdr("Правило"), hdr("Канал"), hdr("К отправке")],
    ...trig.map(r => [r[0], { text: r[1], options: { bold: true } }, r[2], r[3], { text: String(r[4]), options: { align: "right" } }])],
    { x: 0.6, y: 2.65, w: 12.1, colW: [0.8, 4.3, 4.2, 1.6, 1.2], fontSize: 12, color: H.dk1, rowH: 0.42, border: { type: "solid", pt: 0.5, color: GRID }, fontFace: THEME.bodyFontFace, objectName: "triggers" });

  // ================= 10. Персонализация
  s = add("Решение");
  T(s, "Персонализация: повод, тон и детали — из истории лечения");
  const msgs = [
    ["Удаление → имплант · тон «надёжность»", "Здравствуйте, Анна! Это клиника «Ильфа». Около 4 месяцев назад (14.06.2026) у вас было удаление зуба. Сейчас ткани уже зажили — хорошее время подумать о восстановлении: пустое место приводит к смещению соседних зубов. Приглашаем на бесплатную консультацию: имплант или протезирование. На наши работы действует гарантия…"],
    ["Ребёнок · тон «родителю»", "Здравствуйте! Это клиника «Ильфа». Около полугода назад Маша была у нас на приёме. Детям мы рекомендуем профилактический осмотр раз в 3–4 месяца — так легко заметить начальные изменения без сложного лечения. Для детей у нас всё бережно: без спешки и без боли…"],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.6 + i * 4.05;
    card(s, x, 1.45, 3.8, 5.25, C.background2);
    txt(s, msgs[i][0], { x: x + 0.25, y: 1.6, w: 3.3, h: 0.5, fontSize: 13, bold: true, color: C.accent1 });
    txt(s, msgs[i][1], { x: x + 0.25, y: 2.15, w: 3.3, h: 4.4, fontSize: 13, color: C.text1 });
  }
  const tones = [["Родителю ребёнка", N.tones["Родителю ребёнка"], "детские услуги → бережность, без боли"],
    ["Надёжность и гарантии", N.tones["Надёжность и гарантии"], "импланты, коронки, VIP"], ["Сохранить результат", N.tones["Сохранить результат"], "ортодонтия"],
    ["Комфорт", N.tones["Комфорт и безболезненность"], "была седация → тревожный пациент"], ["Забота", N.tones["Забота"], "нейтральный тон"]];
  txt(s, "Тон подбирается автоматически", { x: 8.85, y: 1.45, w: 3.9, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
  tones.forEach((t, i) => {
    const y = 1.95 + i * 0.85;
    txt(s, String(t[1]), { x: 8.85, y, w: 0.9, h: 0.5, fontSize: 22, bold: true, color: C.accent1 });
    txt(s, t[0], { x: 9.8, y, w: 3.0, h: 0.32, fontSize: 14, bold: true });
    txt(s, t[2], { x: 9.8, y: y + 0.32, w: 3.0, h: 0.4, fontSize: 11, color: MUTED });
  });
  txt(s, "Возраста в выгрузке нет: «молодую маму» и «пожилого пациента» определяем по косвенным признакам (детские услуги, протезирование).",
    { x: 8.85, y: 6.25, w: 3.9, h: 0.6, fontSize: 10, color: MUTED, italic: true });

  // ================= 11. MVP и архитектура
  s = add("Решение");
  T(s, "MVP: работающий сервис для администратора клиники");
  const arch = [[fa.FaFolderOpen, "Выгрузка .xls", "из МИС раз в неделю\nили по кнопке"], [fa.FaDatabase, "ETL + хранилище", "Python, Parquet\n(в проде — PostgreSQL)"],
    [fa.FaBrain, "Движок поводов", "сегменты, 12 правил,\nтон, тексты, экономика"], [fa.FaDesktop, "Веб-интерфейс", "Streamlit: дашборд,\nкарточка, рассылки"], [fa.FaPhone, "Администратор", "CSV → звонки, SMS,\nмессенджеры"]];
  for (let i = 0; i < 5; i++) {
    const x = 0.6 + i * 2.5;
    card(s, x, 1.5, 2.2, 2.4, i === 2 ? C.accent1 : C.background2);
    await circleIcon(s, arch[i][0], x + 0.8, 1.7, 0.6, i === 2 ? C.text2 : C.accent1);
    txt(s, arch[i][1], { x: x + 0.15, y: 2.45, w: 1.9, h: 0.4, fontSize: 15, bold: true, align: "center", color: i === 2 ? C.background1 : C.text2 });
    txt(s, arch[i][2], { x: x + 0.15, y: 2.9, w: 1.9, h: 0.9, fontSize: 12, align: "center", color: i === 2 ? C.background1 : C.text1 });
    if (i < 4) s.addShape(pres.shapes.CHEVRON, { x: x + 2.23, y: 2.5, w: 0.22, h: 0.35, fill: { color: C.accent5 }, line: { type: "none" }, objectName: "arrow" });
  }
  const tabs = [["Обзор", "выручка, сезонность, направления, LTV, топ услуг"], ["Сегменты", "3 сегмента из ТЗ + жизненный цикл, фильтры, выгрузка"],
    ["Пациент", "история визитов, поводы, готовый текст сообщения"], ["Рассылки", "очередь «к отправке», календарь будущих поводов, CSV"],
    ["Экономика", "сценарии конверсии и маржи, ROI, пилот с A/B-разметкой"], ["Качество данных", "сверка сумм, журнал ошибок парсинга"]];
  tabs.forEach((t, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.6 + col * 6.15, y = 4.25 + row * 0.8;
    txt(s, [{ text: t[0] + "  ", options: { bold: true, color: C.accent1 } }, { text: t[1] }], { x, y, w: 5.9, h: 0.6, fontSize: 14 });
  });
  txt(s, "Код и инструкция — в репозитории проекта · streamlit run app.py · автотесты, включая сверку с цифрами аналитиков",
    { x: 0.6, y: 6.6, w: 12.1, h: 0.3, fontSize: 11, color: MUTED });

  // ================= 12. Стек
  s = add("Решение");
  T(s, "Стек: просто внедрить сейчас, легко масштабировать потом");
  const stack = [
    ["MVP (уже работает)", C.accent1, [["Python 3 · pandas", "обработка и аналитика"], ["xlrd · PyArrow", "чтение .xls, хранение Parquet"], ["Streamlit · Plotly", "веб-интерфейс и графики"], ["pytest", "автотесты и сверка"]]],
    ["Продакшн (3–6 месяцев)", C.accent2, [["PostgreSQL", "история пациентов, журнал контактов"], ["Airflow / cron + Docker", "еженедельная загрузка, деплой на сервер клиники"], ["SMS-шлюз / WhatsApp Business API", "отправка и статусы доставки"], ["Метабейс / Superset", "дашборд руководителя"]]],
  ];
  for (let k = 0; k < 2; k++) {
    const x = 0.6 + k * 6.15;
    card(s, x, 1.5, 5.95, 5.2);
    txt(s, stack[k][0], { x: x + 0.35, y: 1.7, w: 5.3, h: 0.45, fontSize: 20, bold: true, color: stack[k][1] });
    stack[k][2].forEach((r, i) => {
      txt(s, r[0], { x: x + 0.35, y: 2.4 + i * 1.05, w: 5.3, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
      txt(s, r[1], { x: x + 0.35, y: 2.8 + i * 1.05, w: 5.3, h: 0.4, fontSize: 14, color: MUTED });
    });
  }

  // ================= 13. Экономика решения
  pres.addSection({ title: "Экономика" });
  s = add("Экономика");
  T(s, "Экономика: ~0,9 млн ₽ маржи с первой волны");
  stat(s, 0.6, 1.4, 3.0, fmt(totB.пациентов), "пациентов с поводом «к отправке» уже сейчас");
  stat(s, 3.75, 1.4, 3.0, mln(totB.ожидаемая_выручка), `доп. выручки (базовый сценарий, ~${fmt(totB.ожидаемых_записей)} записей)`);
  stat(s, 6.9, 1.4, 3.0, mln(totB.маржинальная_прибыль), "маржинальной прибыли при марже 50%", C.accent2);
  stat(s, 10.05, 1.4, 2.7, fmt(totB.затраты / 1000, 0) + " тыс. ₽", "переменные затраты: сообщения + время админа", C.accent4);
  const cb = N.camp_base.slice().sort((a, b) => b[5] - a[5]).slice(0, 7).reverse();
  s.addChart(pres.charts.BAR, [{ name: "Ожидаемая выручка, тыс. ₽", labels: cb.map(r => r[0]), values: cb.map(r => Math.round(r[5] / 1000)) }], {
    x: 0.5, y: 3.35, w: 7.4, h: 3.5, barDir: "bar", chartColors: [H.accent1], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0",
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, valAxisHidden: true, catAxisLabelFontSize: 11,
    showTitle: true, title: "Ожидаемая выручка по поводам, тыс. ₽", titleFontSize: 12, titleColor: H.dk2, ...chartText,
  });
  card(s, 8.2, 3.45, 4.5, 3.3);
  txt(s, [
    { text: "Как считали", options: { bold: true, fontSize: 15, color: H.dk2, breakLine: true } },
    { text: "Чек — медиана фактических чеков по целевой услуге (гигиена 9 500 ₽, имплантация 55 000 ₽)", options: { bullet: true, breakLine: true } },
    { text: "Доп. конверсия — допущение: 8% сообщение, 15% звонок", options: { bullet: true, breakLine: true } },
    { text: `Консервативно (4% / 8%): ${mln(totC.ожидаемая_выручка)} выручки, ${mln(totC.маржинальная_прибыль)} маржи`, options: { bullet: true, breakLine: true } },
    { text: "Безубыточность: для большинства поводов достаточно, чтобы записались 1–4% адресатов", options: { bullet: true } },
  ], { x: 8.45, y: 3.6, w: 4.05, h: 3.05, fontSize: 12, paraSpaceAfter: 4 });

  // ================= 14. Пилот
  s = add("Экономика");
  T(s, "Пилот: напоминание о профгигиене с контрольной группой");
  stat(s, 0.6, 1.4, 2.8, "112", "пациентов: один визит с профгигиеной, пауза ≥ 90 дн.");
  stat(s, 3.6, 1.4, 2.8, "78", "в первой волне (пауза ≥ 180 дн.)", C.accent2);
  stat(s, 6.6, 1.4, 2.8, "45%", "после первой гигиены не возвращаются за полгода без напоминания", C.accent3);
  stat(s, 9.6, 1.4, 3.1, "3 пациента", "окупают бюджет 10\u00a0тыс.\u00a0₽ при чеке 9\u00a0тыс.\u00a0₽ и марже 50%", C.accent1);
  const pilot = [[fa.FaFilter, "Отбор", "автоматический: категория «Гигиена», 4 шаблона (взрослый 68, детский 35, подростковый 7, брекеты 2)"],
    [fa.FaRandom, "A/B", "75% — сообщение, 25% — контроль. Эффект = разница доли записей за 30–60 дней"],
    [fa.FaExclamationTriangle, "Честно о размере", "78 человек проверяют процесс. Для статистики (45% → 60%) нужно 173 в группе → объединяем все поводы гигиены (288 сейчас)"]];
  for (let i = 0; i < 3; i++) {
    const x = 0.6 + i * 4.1;
    card(s, x, 3.75, 3.85, 2.95);
    await circleIcon(s, pilot[i][0], x + 0.25, 3.95, 0.55, i === 2 ? C.accent3 : C.accent1);
    txt(s, pilot[i][1], { x: x + 0.95, y: 4.0, w: 2.7, h: 0.45, fontSize: 17, bold: true, color: C.text2 });
    txt(s, pilot[i][2], { x: x + 0.25, y: 4.7, w: 3.4, h: 1.9, fontSize: 13 });
  }

  // ================= 15. Дорожная карта
  s = add("Экономика");
  T(s, "Дорожная карта внедрения");
  const road = [
    ["0–2 недели", "Пилот", ["Гигиена: 78 + A/B", "Ручной прозвон 16 незавершённых", "Сверка контактов в МИС"]],
    ["1–2 месяца", "Все 12 поводов", ["Еженедельная выгрузка", "Журнал контактов и записей", "Итоги A/B → настройка текстов"]],
    ["3–6 месяцев", "Автоматизация", ["SMS / WhatsApp через API", "PostgreSQL + сервер клиники", "Дашборд руководителя"]],
    ["6–12 месяцев", "Умный маркетинг", ["Модель вероятности возврата", "Планы лечения из МИС", "NPS и отзывы после визита"]],
  ];
  s.addShape(pres.shapes.LINE, { x: 0.95, y: 2.05, w: 9.3, h: 0, line: { color: H.accent5, width: 3 }, objectName: "timeline" });
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.1;
    s.addShape(pres.shapes.OVAL, { x: x + 0.15, y: 1.85, w: 0.4, h: 0.4, fill: { color: i === 0 ? C.accent2 : C.accent1 }, line: { type: "none" }, objectName: "milestone" });
    txt(s, road[i][0], { x, y: 1.25, w: 2.8, h: 0.4, fontSize: 14, bold: true, color: MUTED });
    card(s, x, 2.55, 2.85, 3.6);
    txt(s, road[i][1], { x: x + 0.25, y: 2.75, w: 2.4, h: 0.5, fontSize: 19, bold: true, color: C.text2 });
    txt(s, road[i][2].map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < road[i][2].length - 1 } })), { x: x + 0.25, y: 3.35, w: 2.45, h: 2.6, fontSize: 14, paraSpaceAfter: 8 });
  }
  txt(s, "Метрики успеха: доля вернувшихся за 90 дней (сейчас 54%), выручка от напоминаний, конверсия по каждому поводу",
    { x: 0.6, y: 6.4, w: 12.1, h: 0.4, fontSize: 13, color: C.text2, bold: true });

  // ================= 16. Итог
  pres.addSection({ title: "Итог" });
  s = add("Итог", "TITLE_DARK");
  T(s, "Клиника пишет пациенту тогда, когда ему это действительно нужно");
  s.addText(`8 652 карточки → 1 918 историй → 12 поводов → ${fmt(totB.пациентов)} персональных сообщений уже сегодня. Начинаем с пилота по гигиене через 2 недели.`, { placeholder: "body" });

  await pres.writeFile({ fileName: OUT });
  if (APPLY_THEME) {
    const { applyTheme } = require(APPLY_THEME);
    await applyTheme(OUT, THEME);
  }
  console.log("written", OUT);
})();
