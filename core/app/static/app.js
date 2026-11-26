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
      var u = new SpeechSynthesisUtterance(t ? t.textContent : "");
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

  // 첫 제목으로 초점 이동 (스크린리더가 바로 결과를 읽기 시작)
  var h1 = document.querySelector("main h1");
  if (h1 && document.querySelector(".toc")) { h1.setAttribute("tabindex", "-1"); h1.focus(); }
})();
