// 들리는 강의노트 - 내려받은 결과 HTML의 화면 설정
// 원칙: 스크린리더와 충돌하지 않도록 자동으로 말하지 않는다.
//       '읽어주기'는 스크린리더를 쓰지 않는 저시력 사용자를 위한 선택 기능이며 기본은 꺼져 있다.
(function () {
  var root = document.documentElement;
  var live = document.getElementById("live");
  function save(k, v) { try { localStorage.setItem("hn-" + k, v); } catch (e) {} }
  function load(k) { try { return localStorage.getItem("hn-" + k); } catch (e) { return null; } }
  function announce(msg) { if (live) { live.textContent = ""; setTimeout(function () { live.textContent = msg; }, 50); } }

  // 고대비
  var bc = document.getElementById("btn-contrast");
  function setContrast(on) {
    root.setAttribute("data-contrast", on ? "high" : "normal");
    if (bc) bc.setAttribute("aria-pressed", on ? "true" : "false");
  }
  setContrast(load("contrast") === "high");
  if (bc) bc.addEventListener("click", function () {
    var on = bc.getAttribute("aria-pressed") !== "true";
    setContrast(on); save("contrast", on ? "high" : "normal");
    announce(on ? "고대비 화면을 켰습니다." : "고대비 화면을 껐습니다.");
  });

  // 글자 크기 (1.0 ~ 2.0배)
  var scale = parseFloat(load("scale")) || 1;
  function setScale(s) { scale = Math.min(2, Math.max(0.9, s)); root.style.setProperty("--scale", scale); save("scale", scale); }
  setScale(scale);
  document.querySelectorAll("[data-size]").forEach(function (b) {
    b.addEventListener("click", function () {
      var d = parseInt(b.getAttribute("data-size"), 10);
      setScale(d === 0 ? 1 : scale + d * 0.15);
      announce("글자 크기 " + Math.round(scale * 100) + "퍼센트");
    });
  });

  // 읽어주기 (선택)
  var bs = document.getElementById("btn-speech");
  var canSpeak = "speechSynthesis" in window;
  function setSpeech(on) {
    if (bs) bs.setAttribute("aria-pressed", on ? "true" : "false");
    document.querySelectorAll(".speak").forEach(function (b) { b.hidden = !on; });
    if (!on && canSpeak) speechSynthesis.cancel();
  }
  if (!canSpeak && bs) bs.hidden = true;
  setSpeech(load("speech") === "on");
  if (bs) bs.addEventListener("click", function () {
    var on = bs.getAttribute("aria-pressed") !== "true";
    setSpeech(on); save("speech", on ? "on" : "off");
    announce(on ? "각 설명 아래에 소리로 듣기 단추를 보여 줍니다. 스크린리더를 쓰는 중이면 꺼 두세요." : "소리로 듣기 단추를 숨겼습니다.");
  });
  // 이 단추가 읽는 중이면 멈추기만 하고, 다른 설명을 읽는 중이면 그것을 멈추고 바로 이 설명을 읽는다.
  // (예전에는 다른 설명을 읽는 중에 누르면 멈추기만 해서 두 번 눌러야 했다)
  var reading = null;   // 지금 읽고 있는 단추
  // 단추마다 쉴 때의 글자가 다를 수 있다 ('표 1 전체 듣기'). data-idle 이 없으면 기본 글자
  function idle(b) { b.textContent = b.getAttribute("data-idle") || "이 설명 소리로 듣기"; if (reading === b) reading = null; }
  document.querySelectorAll(".speak").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!canSpeak) return;
      var mine = reading === b;
      if (reading) idle(reading);
      speechSynthesis.cancel();
      if (mine) return;
      var t = document.getElementById(b.getAttribute("data-target"));
      // 목록(값 한 줄씩)이면 줄마다 마침표로 끊어 읽는다. 그냥 이으면 '28%교육'처럼 붙어 들린다
      var items = t ? t.querySelectorAll("li") : [];
      var said = !t ? "" : items.length ? Array.prototype.map.call(items, function (li) { return li.textContent; }).join(". ") : t.textContent;
      var u = new SpeechSynthesisUtterance((b.getAttribute("data-prefix") || "") + " " + said);
      u.lang = "ko-KR"; u.rate = 1.0;
      u.onend = u.onerror = function () { if (reading === b) idle(b); };
      b.textContent = "멈추기";
      reading = b;
      speechSynthesis.speak(u);
    });
  });

  // 표가 가로로 넘칠 때만 스크롤 영역(Tab 멈춤, "가로로 스크롤 가능")으로 알린다. 글자 크기·창 너비가 바뀌면 다시 잰다.
  // (넘치지 않는데도 멈춤을 두면 키보드·스크린리더 사용자가 할 일 없는 곳에 한 번씩 더 멈춘다)
  var wraps = document.querySelectorAll(".table-wrap");
  function measureTables() {
    wraps.forEach(function (w) {
      if (w.scrollWidth > w.clientWidth + 1) {
        w.setAttribute("tabindex", "0"); w.setAttribute("role", "region");
        w.setAttribute("aria-label", (w.getAttribute("data-label") || "표") + ", 가로로 스크롤 가능");
      } else {
        w.removeAttribute("tabindex"); w.removeAttribute("role"); w.removeAttribute("aria-label");
      }
    });
  }
  measureTables();
  window.addEventListener("resize", measureTables);
  document.querySelectorAll("[data-size]").forEach(function (b) { b.addEventListener("click", measureTables); });
  document.querySelectorAll("details").forEach(function (d) { d.addEventListener("toggle", measureTables); });

  // 그래프 소리로 듣기: 값이 클수록 높은 음, 소리는 왼쪽 귀에서 오른쪽 귀로.
  // 화면(React) 쪽 frontend/src/utils/sonify.ts 와 같은 규칙이다. 한쪽을 바꾸면 다른 쪽도 바꾼다.
  var LOW_HZ = 220, HIGH_HZ = 880, NOTE = 0.35, GAP = 0.1, START_DELAY = 1.2, MAX_SERIES = 6;
  var AC = window.AudioContext;
  var stopCurrent = null, resetCurrent = null; // 화면 전체에서 한 번에 하나만 들려준다
  function parseNumber(cell) {
    var m = String(cell).replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
    if (!m) return null;
    var v = Number(m[0]);
    return isFinite(v) ? v : null;
  }
  function buildSeries(rows) {
    var head = rows[0] || [], body = rows.slice(1), out = [];
    for (var col = 1; col < head.length; col++) {
      var points = [];
      for (var i = 0; i < body.length; i++) {
        var raw = String(body[i][col] == null ? "" : body[i][col]).trim();
        var v = parseNumber(raw);
        if (v !== null) points.push({ label: String(body[i][0] || "").trim() || (i + 1) + "번째", raw: raw, value: v });
      }
      if (points.length >= 2) out.push({ name: String(head[col] || "").trim() || col + "번째 열", points: points });
    }
    return out.slice(0, MAX_SERIES);
  }
  function pitchFor(v, min, max) {
    if (max === min) return Math.sqrt(LOW_HZ * HIGH_HZ);
    return LOW_HZ * Math.pow(HIGH_HZ / LOW_HZ, (v - min) / (max - min));
  }
  function extremes(s) {
    var hi = s.points[0], lo = s.points[0];
    s.points.forEach(function (p) { if (p.value > hi.value) hi = p; if (p.value < lo.value) lo = p; });
    return { high: hi, low: lo };
  }
  function playSeries(s, onEnd) {
    var ctx = new AC(), vals = s.points.map(function (p) { return p.value; });
    var min = Math.min.apply(null, vals), max = Math.max.apply(null, vals), n = s.points.length;
    var start = ctx.currentTime + START_DELAY;
    s.points.forEach(function (p, i) {
      var at = start + i * (NOTE + GAP);
      var osc = ctx.createOscillator(); osc.type = "triangle"; osc.frequency.value = pitchFor(p.value, min, max);
      var g = ctx.createGain();
      g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(0.25, at + 0.03);
      g.gain.setValueAtTime(0.25, at + NOTE - 0.06); g.gain.linearRampToValueAtTime(0, at + NOTE);
      var pan = ctx.createStereoPanner(); pan.pan.value = n > 1 ? -0.8 + (1.6 * i) / (n - 1) : 0;
      osc.connect(g).connect(pan).connect(ctx.destination);
      osc.start(at); osc.stop(at + NOTE);
    });
    var timer = setTimeout(function () { ctx.close(); onEnd(); }, (START_DELAY + n * (NOTE + GAP)) * 1000 + 100);
    return function () { clearTimeout(timer); ctx.close(); };
  }
  if (typeof AC === "function") document.querySelectorAll(".graph-sound[data-rows]").forEach(function (box) {
    var series;
    try { series = buildSeries(JSON.parse(box.getAttribute("data-rows"))); } catch (e) { return; }
    if (!series.length) return;
    var label = box.getAttribute("data-label") || "그림";
    var help = document.createElement("p"); help.className = "help";
    help.textContent = label + "의 값을 소리로 들려줍니다. 높은 음일수록 큰 값이고, 소리는 왼쪽 귀에서 오른쪽 귀로 움직입니다.";
    box.appendChild(help);
    var buttons = [];
    function idleText(s) { return s.name + " 소리로 듣기 (값 " + s.points.length + "개)"; }
    function resetAll() { buttons.forEach(function (b, i) { b.textContent = idleText(series[i]); b.removeAttribute("data-playing"); }); }
    series.forEach(function (s, i) {
      var b = document.createElement("button"); b.type = "button"; b.textContent = idleText(s);
      b.addEventListener("click", function () {
        var was = b.hasAttribute("data-playing");
        if (stopCurrent) { stopCurrent(); stopCurrent = null; }
        if (resetCurrent) { resetCurrent(); resetCurrent = null; }
        if (was) { announce("소리를 멈췄습니다."); return; }
        var first = s.points[0].label, last = s.points[s.points.length - 1].label;
        announce(label + " " + s.name + ": 값 " + s.points.length + "개를 " + first + "부터 " + last + "까지 소리로 들려줍니다.");
        b.setAttribute("data-playing", ""); b.textContent = "멈추기 (" + s.name + ")";
        resetCurrent = resetAll;
        stopCurrent = playSeries(s, function () {
          stopCurrent = null; resetCurrent = null; resetAll();
          var ex = extremes(s);
          announce("재생이 끝났습니다. 가장 높은 음은 " + ex.high.label + " " + ex.high.raw + ", 가장 낮은 음은 " + ex.low.label + " " + ex.low.raw + "입니다.");
        });
      });
      buttons.push(b); box.appendChild(b);
    });
    box.hidden = false;
  });


  // 첫 제목으로 초점 이동 (스크린리더가 바로 결과를 읽기 시작)
  var h1 = document.querySelector("main h1");
  if (h1 && document.querySelector(".toc")) { h1.setAttribute("tabindex", "-1"); h1.focus(); }
})();
