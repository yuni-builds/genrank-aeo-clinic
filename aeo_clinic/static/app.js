/* AEO Clinic — 외부 라이브러리 없이 동작하는 작은 상호작용들.
   1) 처방 코드 복사 버튼  2) Before→After 예상 점수 시뮬레이터
   3) 진단 저장(localStorage)  4) 내 진단 기록 목록 */
(function () {
  "use strict";

  var SAVED_KEY = "aeo_clinic_saved_v1";

  function gradeFor(total) {
    if (total >= 80) return { letter: "A", label: "AI 추천 상위권" };
    if (total >= 65) return { letter: "B", label: "노출 양호" };
    if (total >= 50) return { letter: "C", label: "개선 여지" };
    if (total >= 35) return { letter: "D", label: "차단 원인 있음" };
    return { letter: "E", label: "AI가 읽지 못하는 상태" };
  }

  function fmt(n) {
    var r = Math.round(n * 10) / 10;
    return Math.abs(r - Math.round(r)) < 0.001 ? String(Math.round(r)) : r.toFixed(1);
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-1000px";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      done();
    } catch (e) {
      /* noop */
    }
    document.body.removeChild(ta);
  }

  /* 1) 복사 버튼 */
  document.addEventListener("click", function (ev) {
    var btn = ev.target && ev.target.closest ? ev.target.closest("[data-copy-target]") : null;
    if (!btn) return;
    var el = document.getElementById(btn.getAttribute("data-copy-target"));
    if (!el) return;
    var text = el.innerText || el.textContent || "";

    var done = function () {
      if (!btn.getAttribute("data-original")) btn.setAttribute("data-original", btn.textContent);
      btn.textContent = "복사됨 ✓";
      btn.classList.add("is-copied");
      window.setTimeout(function () {
        btn.textContent = btn.getAttribute("data-original");
        btn.classList.remove("is-copied");
      }, 1800);
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text, done);
      });
    } else {
      fallbackCopy(text, done);
    }
  });

  /* 2) Before → After 시뮬레이터 */
  function initSimulator() {
    var boxes = document.querySelectorAll('input[name="fix"]');
    if (!boxes.length) return;
    var beforeEl = document.getElementById("sim-before");
    var afterEl = document.getElementById("sim-after");
    var gradeEl = document.getElementById("sim-grade");
    var deltaEl = document.getElementById("sim-delta");
    var meterEl = document.getElementById("sim-meter-fill");
    if (!beforeEl || !afterEl) return;
    var before = parseFloat(beforeEl.textContent) || 0;

    function update() {
      var gain = 0;
      var count = 0;
      Array.prototype.forEach.call(boxes, function (b) {
        if (b.checked) {
          gain += parseFloat(b.getAttribute("data-gain")) || 0;
          count += 1;
        }
      });
      var after = Math.min(100, Math.round((before + gain) * 10) / 10);
      var g = gradeFor(after);
      afterEl.textContent = fmt(after);
      if (meterEl) meterEl.style.width = after + "%";
      if (gradeEl) {
        gradeEl.textContent = "등급 " + g.letter + " · " + g.label;
        gradeEl.className = "sim-pill grade-" + g.letter.toLowerCase();
      }
      if (deltaEl) {
        if (count === 0) {
          deltaEl.innerHTML = "체크한 항목 없음 · <strong>+0.0점</strong>";
        } else {
          deltaEl.innerHTML =
            "선택 " + count + "개 · <strong>+" + (Math.round(gain * 10) / 10).toFixed(1) + "점</strong>";
        }
      }
    }

    Array.prototype.forEach.call(boxes, function (b) {
      b.addEventListener("change", update);
    });
    var allBtn = document.getElementById("sim-all");
    var clearBtn = document.getElementById("sim-clear");
    if (allBtn) allBtn.addEventListener("click", function () {
      Array.prototype.forEach.call(boxes, function (b) { b.checked = true; });
      update();
    });
    if (clearBtn) clearBtn.addEventListener("click", function () {
      Array.prototype.forEach.call(boxes, function (b) { b.checked = false; });
      update();
    });
    update();
  }

  /* 3·4) 저장한 진단 */
  function readSaved() {
    try {
      var raw = window.localStorage.getItem(SAVED_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) {
      return [];
    }
  }

  function writeSaved(arr) {
    try {
      window.localStorage.setItem(SAVED_KEY, JSON.stringify(arr));
    } catch (e) {
      /* 저장소를 못 쓰는 브라우저에서도 화면은 그대로 동작 */
    }
  }

  function initSaveButton() {
    var btn = document.getElementById("save-report");
    if (!btn) return;
    var status = document.getElementById("save-status");
    btn.addEventListener("click", function () {
      var slug = btn.getAttribute("data-slug") || "";
      var name = btn.getAttribute("data-name") || "";
      var score = parseFloat(btn.getAttribute("data-score")) || 0;
      if (!slug) return;
      var arr = readSaved();
      var now = new Date().toISOString();
      var found = false;
      arr.forEach(function (item) {
        if (item.slug === slug) {
          item.name = name;
          item.score = score;
          item.savedAt = now;
          found = true;
        }
      });
      if (!found) arr.push({ slug: slug, name: name, score: score, savedAt: now });
      writeSaved(arr);
      if (status) status.textContent = "저장됨 ✓ (" + arr.length + "개)";
      btn.textContent = "저장됨 ✓";
      window.setTimeout(function () {
        btn.textContent = "이 진단 저장";
      }, 1800);
    });
  }

  function initSavedList() {
    var listEl = document.getElementById("saved-list");
    if (!listEl) return;
    var emptyEl = document.getElementById("saved-empty");
    var clearBtn = document.getElementById("clear-saved");
    var countEl = document.getElementById("saved-count");

    function esc(s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    }

    function render() {
      var arr = readSaved().slice().sort(function (a, b) {
        return String(b.savedAt || "").localeCompare(String(a.savedAt || ""));
      });
      listEl.innerHTML = "";
      if (emptyEl) emptyEl.hidden = arr.length > 0;
      if (clearBtn) clearBtn.hidden = arr.length === 0;
      if (countEl) countEl.textContent = arr.length ? arr.length + "개" : "";
      arr.forEach(function (item) {
        var score = parseFloat(item.score) || 0;
        var g = gradeFor(score);
        var a = document.createElement("a");
        a.className = "saved-item";
        a.href = "/rx/" + encodeURIComponent(item.slug);
        var date = item.savedAt ? String(item.savedAt).slice(0, 10) : "";
        a.innerHTML =
          '<span class="saved-name">' + esc(item.name) + "</span>" +
          '<span class="saved-score grade-' + g.letter.toLowerCase() + '">' + esc(fmt(score)) + "/100 · " + g.letter + "</span>" +
          '<span class="saved-date">' + esc(date) + " 저장</span>";
        listEl.appendChild(a);
      });
    }

    if (clearBtn) clearBtn.addEventListener("click", function () {
      if (window.confirm("저장한 진단 기록을 모두 지울까요?")) {
        writeSaved([]);
        render();
      }
    });
    render();
  }

  function init() {
    initSimulator();
    initSaveButton();
    initSavedList();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
