// 들리는 강의노트 - 화면 설정  [담당: 남서현]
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
  document.querySelectorAll(".speak").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!canSpeak) return;
      if (speechSynthesis.speaking) { speechSynthesis.cancel(); b.textContent = "이 설명 소리로 듣기"; return; }
      var t = document.getElementById(b.getAttribute("data-target"));
      var u = new SpeechSynthesisUtterance(t ? t.textContent : "");
      u.lang = "ko-KR"; u.rate = 1.0;
      u.onend = function () { b.textContent = "이 설명 소리로 듣기"; };
      b.textContent = "멈추기";
      speechSynthesis.speak(u);
    });
  });

  // 업로드 중 안내
  var form = document.getElementById("upload") || (document.getElementById("submit") && document.getElementById("submit").form);
  if (form) form.addEventListener("submit", function () {
    var st = document.getElementById("status"), btn = document.getElementById("submit");
    if (st) st.textContent = "처리 중입니다. 그래프가 많으면 1~2분 걸릴 수 있습니다. 끝나면 결과 화면으로 이동합니다.";
    if (btn) { btn.setAttribute("aria-disabled", "true"); btn.textContent = "처리 중…"; }
  });

  // 결과 화면: 첫 제목으로 초점 이동 (스크린리더가 바로 결과를 읽기 시작)
  var h1 = document.querySelector("main h1");
  var aiH = document.getElementById("ai-h");
  if (aiH) aiH.focus();
  else if (h1 && document.querySelector(".toc")) { h1.setAttribute("tabindex", "-1"); h1.focus(); }
})();
