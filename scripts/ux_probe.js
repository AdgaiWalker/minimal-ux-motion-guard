/* Minimal UX Motion Guard - Framework-Agnostic Isomorphic UX Physics Probe */
(function () {
  if (typeof window === "undefined" || window.__UX_GUARD__) return;
  var now = function () { return (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now(); };
  var bootMs = now();
  var state = {
    cls: 0,
    clsSources: [],
    longTasks: 0,
    hesitationMs: 0,
    deadClicks: [],
    rageClicks: [],
    peekAndBails: [],
    repeatManualToggles: [],
    episodes: []
  };

  function cssPath(el) {
    if (!el || el.nodeType !== 1) return "unknown";
    if (el.id) return "#" + el.id;
    var tag = el.tagName.toLowerCase();
    var cls = (typeof el.className === "string" && el.className.trim())
      ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".")
      : "";
    return tag + cls;
  }

  function isVisible(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.hidden || el.closest("[hidden], template")) return false;
    var closedDlg = el.closest("dialog:not([open])");
    if (closedDlg) return false;
    var parentDetails = el.parentElement && el.parentElement.closest ? el.parentElement.closest("details:not([open])") : null;
    if (parentDetails && el.tagName !== "SUMMARY") return false;
    var cs = window.getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity || "1") < 0.02) return false;
    var r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  }

  if (typeof PerformanceObserver === "function") {
    try {
      new PerformanceObserver(function (list) {
        list.getEntries().forEach(function (e) {
          if (!e.hadRecentInput && typeof e.value === "number") {
            state.cls += e.value;
            if (e.sources && e.sources[0] && e.sources[0].node) {
              var s = cssPath(e.sources[0].node);
              if (state.clsSources.indexOf(s) < 0) state.clsSources.push(s);
            }
          }
        });
      }).observe({ type: "layout-shift", buffered: true });
    } catch (_) {}
    try {
      new PerformanceObserver(function (list) {
        state.longTasks += list.getEntries().length;
      }).observe({ type: "longtask", buffered: true });
    } catch (_) {}
  }

  var clickTimes = new WeakMap();
  var peekState = new WeakMap();
  var toggleCounts = new WeakMap();
  var RAW_SECRET_RE = /-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----|\bAKID[A-Za-z0-9]{12,}\b|[a-zA-Z][a-zA-Z0-9+.-]*:\/\/[^\s/@'"]+:[^\s/@'"]+@|(?:password|passwd|secret_key|private_key|密码|口令)\s*[:=]\s*[A-Za-z0-9_!@#$%^&*+=./-]{4,}/i;
  var PROMPT_INTENT_RE = /(AI|Agent|密钥|密码|服务器)/i;
  var PROMPT_NEG_GUARD_RE = /(?:请勿|严禁|切勿|禁止|不要|never|do not)[\s\S]{0,60}(?:密码|私钥|密钥|明文|凭据|secret|password|private key)/i;

  document.addEventListener("click", function (e) {
    var t = e && e.target;
    if (!t || !t.closest) return;
    if (!state.hesitationMs) state.hesitationMs = Math.round(now() - bootMs);
    var host = t.closest("details, dialog");
    if (host && peekState.has(host) && !t.closest("summary")) peekState.get(host).acted = true;

    var inter = t.closest("button, a[href], input, select, textarea, summary, label, [role='button'], [tabindex]");
    if (inter && (inter.disabled || inter.getAttribute("aria-disabled") === "true")) {
      state.deadClicks.push(cssPath(inter));
      return;
    }
    if (!inter) {
      var cs = window.getComputedStyle(t);
      if (cs.cursor === "pointer" || t.closest(".fake-btn, .tag, .badge, [data-clickable]")) {
        state.deadClicks.push(cssPath(t));
        return;
      }
    }
    var btn = t.closest("button, [role='button']");
    if (btn) {
      var ts = now();
      var arr = (clickTimes.get(btn) || []).filter(function (x) { return ts - x <= 1200; });
      arr.push(ts);
      clickTimes.set(btn, arr);
      if (arr.length >= 3) {
        state.rageClicks.push(cssPath(btn));
        clickTimes.set(btn, []);
      }
    }
  }, true);

  document.addEventListener("toggle", function (e) {
    var d = e && e.target;
    if (!d || d.tagName !== "DETAILS") return;
    if (d.open) {
      peekState.set(d, { at: now(), acted: false });
      var c = (toggleCounts.get(d) || 0) + 1;
      toggleCounts.set(d, c);
      if (c >= 2) state.repeatManualToggles.push(cssPath(d));
    } else if (peekState.has(d)) {
      var info = peekState.get(d);
      peekState.delete(d);
      if (!info.acted && (now() - info.at) <= 2000) state.peekAndBails.push(cssPath(d));
    }
  }, true);

  function snapshotVisible() {
    var interactive = [];
    var unnamedControls = [];
    var smallTargets = [];
    var nodes = document.querySelectorAll("button, a[href], input:not([type='hidden']), select, textarea, summary, [role='button']");
    nodes.forEach(function (el) {
      if (!isVisible(el)) return;
      var r = el.getBoundingClientRect();
      var label = (
        el.getAttribute("aria-label") ||
        (el.labels && el.labels[0] && el.labels[0].innerText) ||
        el.innerText ||
        el.value ||
        el.getAttribute("placeholder") ||
        el.getAttribute("title") ||
        ""
      ).trim();
      var sel = cssPath(el);
      var disabled = Boolean(el.disabled || el.getAttribute("aria-disabled") === "true");
      interactive.push({ selector: sel, tag: el.tagName.toLowerCase(), label: label.slice(0, 40), disabled: disabled, w: Math.round(r.width), h: Math.round(r.height) });
      if (!label) unnamedControls.push(sel);
      if (r.height < 36 || r.width < 36) smallTargets.push({ selector: sel, w: Math.round(r.width), h: Math.round(r.height) });
    });

    var staticGuides = [];
    var tutorialRe = /还没有.{0,12}[？?]|新手指南|使用教程|选型参考|常见问题|Getting Started|Before you begin/i;
    document.querySelectorAll("p, summary, aside, .tutorial, .guide, .onboarding, [role='alert']").forEach(function (el) {
      if (!isVisible(el)) return;
      var txt = (el.innerText || "").trim();
      if (el.getAttribute("role") === "alert" || tutorialRe.test(txt)) {
        staticGuides.push({ selector: cssPath(el), sample: txt.slice(0, 48) });
      }
    });

    var unguardedForms = [];
    document.querySelectorAll("form").forEach(function (f) {
      if (f.querySelector("[required]") && !f.noValidate) {
        unguardedForms.push(cssPath(f));
      }
    });

    var badAnimations = [];
    var layoutProps = /^(height|width|top|left|right|bottom|margin|padding)/i;
    var kfMetaKeys = { offset: 1, computedOffset: 1, easing: 1, composite: 1 };
    if (typeof document.getAnimations === "function") {
      document.getAnimations().forEach(function (anim) {
        var timing = anim.effect && anim.effect.getTiming ? anim.effect.getTiming() : {};
        var dur = typeof timing.duration === "number" ? timing.duration : 0;
        var easing = typeof timing.easing === "string" ? timing.easing.trim() : "";
        var target = anim.effect && anim.effect.target ? cssPath(anim.effect.target) : "unknown";
        var kfProps = [];
        if (anim.effect && typeof anim.effect.getKeyframes === "function") {
          anim.effect.getKeyframes().forEach(function (kf) {
            Object.keys(kf).forEach(function (k) {
              if (!kfMetaKeys[k] && kfProps.indexOf(k) < 0) kfProps.push(k);
              if (layoutProps.test(k)) badAnimations.push({ selector: target, reason: "layout_thrash_" + k });
            });
          });
        }
        var onlyCompositor = kfProps.length > 0 && kfProps.every(function (p) {
          return p === "transform" || p === "opacity";
        });
        var allowedSpringRelease = easing.indexOf("linear(") === 0 && onlyCompositor && dur <= 450;
        if (dur > 240 && timing.iterations !== Infinity && !allowedSpringRelease) {
          badAnimations.push({ selector: target, reason: "duration_gt_240ms", duration: dur });
        }
      });
    }

    var isReducedMotion = Boolean(
      (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) ||
      (document.documentElement && document.documentElement.getAttribute("data-reduce-motion") === "true")
    );
    var degradedTransitions = [];
    if (!isReducedMotion) {
      document.querySelectorAll(".ux-btn-squish, [data-ux-spring], .btn").forEach(function (el) {
        if (el.closest("template")) return;
        var cs = window.getComputedStyle(el);
        var durs = String(cs.transitionDuration || "0s").split(",");
        var allZero = durs.every(function (p) {
          var v = parseFloat(p.trim());
          return isNaN(v) || v <= 0;
        });
        if (allZero) {
          degradedTransitions.push({
            selector: cssPath(el),
            transitionDuration: cs.transitionDuration || "0s",
            transitionProperty: cs.transitionProperty || "all"
          });
        }
      });
    }

    var singleStrokeViolations = [];
    document.querySelectorAll("[data-ux-single-stroke], .ux-single-stroke").forEach(function (container) {
      if (container.closest("template")) return;
      container.querySelectorAll("button, .btn, [role='button']").forEach(function (btn) {
        if (btn === container || btn.closest("template")) return;
        var cs = window.getComputedStyle(btn);
        var sides = [
          [parseFloat(cs.borderTopWidth || "0"), cs.borderTopStyle],
          [parseFloat(cs.borderRightWidth || "0"), cs.borderRightStyle],
          [parseFloat(cs.borderBottomWidth || "0"), cs.borderBottomStyle],
          [parseFloat(cs.borderLeftWidth || "0"), cs.borderLeftStyle]
        ];
        var maxW = 0;
        sides.forEach(function (s) {
          if (s[1] && s[1] !== "none" && s[0] > maxW) maxW = s[0];
        });
        if (maxW > 0.2) {
          singleStrokeViolations.push({
            container: cssPath(container),
            selector: cssPath(btn),
            borderWidth: Math.round(maxW * 100) / 100
          });
        }
      });
    });

    var missingTabularNums = [];
    document.querySelectorAll("[data-tabular], .log-time, .ping-ms, .metric-val").forEach(function (el) {
      if (el.closest("template")) return;
      var cs = window.getComputedStyle(el);
      var fvn = (cs.fontVariantNumeric || "").toLowerCase();
      var ffs = (cs.fontFeatureSettings || "").toLowerCase();
      if (fvn.indexOf("tabular-nums") < 0 && ffs.indexOf("tnum") < 0) {
        missingTabularNums.push({
          selector: cssPath(el),
          fontVariantNumeric: cs.fontVariantNumeric || "normal"
        });
      }
    });

    var visibleStatusBlocks = [];
    document.querySelectorAll("[role='status'], [role='alert'], .missing-guidance, .missing-item-guide, .error-msg, dialog[open], form, section, details[open]").forEach(function (el) {
      if (!isVisible(el)) return;
      var txt = (el.innerText || "").trim();
      if (txt) visibleStatusBlocks.push(cssPath(el) + "::" + txt.slice(0, 40));
    });

    var emojiRe = /[\uD83C-\uDBFF][\uDC00-\uDFFF]|[\u2600-\u26FF]/;
    var bodyText = (document.body && document.body.innerText) || "";
    var hasEmoji = emojiRe.test(bodyText);

    var unsafePrompts = [];
    document.querySelectorAll('pre[id*="prompt"], [data-ai-prompt]').forEach(function (el) {
      var txt = (el.textContent || el.innerText || "").trim();
      if (!txt) return;
      var sel = cssPath(el);
      if (RAW_SECRET_RE.test(txt)) {
        unsafePrompts.push({ selector: sel, reason: "secret_leak", sample: txt.slice(0, 48) });
      } else if (PROMPT_INTENT_RE.test(txt) && !PROMPT_NEG_GUARD_RE.test(txt)) {
        unsafePrompts.push({ selector: sel, reason: "missing_negative_guard", sample: txt.slice(0, 48) });
      }
    });

    return {
      vw: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
      horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      interactive: interactive,
      unnamedControls: unnamedControls,
      smallTargets: smallTargets,
      staticGuides: staticGuides,
      unguardedForms: unguardedForms,
      badAnimations: badAnimations,
      degradedTransitions: degradedTransitions,
      singleStrokeViolations: singleStrokeViolations,
      missingTabularNums: missingTabularNums,
      unsafePrompts: unsafePrompts,
      visibleStatusBlocks: visibleStatusBlocks,
      hasEmoji: hasEmoji,
      cls: Math.round(state.cls * 1000) / 1000,
      clsSources: state.clsSources.slice(),
      physics: {
        hesitationMs: state.hesitationMs,
        deadClicks: state.deadClicks.slice(),
        rageClicks: state.rageClicks.slice(),
        peekAndBails: state.peekAndBails.slice(),
        repeatManualToggles: state.repeatManualToggles.slice()
      }
    };
  }

  function diffSnapshots(before, after) {
    var prevSet = {};
    (before.visibleStatusBlocks || []).forEach(function (k) { prevSet[k] = true; });
    var revealed = (after.visibleStatusBlocks || []).filter(function (k) { return !prevSet[k]; });
    var prevInter = {};
    (before.interactive || []).forEach(function (it) { prevInter[it.selector] = true; });
    var revealedControls = (after.interactive || []).filter(function (it) { return !prevInter[it.selector]; });
    var activeEl = document.activeElement;
    return {
      revealedBlocks: revealed,
      revealedControls: revealedControls.map(function (c) { return c.selector; }),
      activeSelector: activeEl ? cssPath(activeEl) : "none",
      activeAriaInvalid: activeEl && activeEl.getAttribute ? activeEl.getAttribute("aria-invalid") : null,
      onDemandTriggered: revealed.length > 0 || revealedControls.length > 0
    };
  }

  async function checkTombstones(tombstones) {
    var violations = [];
    for (var ti = 0; ti < (tombstones || []).length; ti += 1) {
      var tb = tombstones[ti];
      var sels = tb.selectors || [];
      if (tb.verb === "borderless_shell") {
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (el) {
            var cs = window.getComputedStyle(el);
            var bt = parseFloat(cs.borderTopWidth || "0");
            var bs = cs.boxShadow || "none";
            if (bt > 0.5 || (bs && bs !== "none")) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_BORDERLESS_SHELL",
                selector: sel,
                message: tb.id + " 违背去卡片模板墓碑（检测到边框或阴影）：" + (tb.title || sel)
              });
            }
          });
        });
      } else if (tb.verb === "rest_hidden") {
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (el) {
            if (isVisible(el)) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_REST_HIDDEN",
                selector: sel,
                message: tb.id + " 违背静息必隐墓碑（页面加载即暴露给用户）：" + sel
              });
            }
          });
        });
      } else if (tb.verb === "primary_enabled") {
        var matched = [];
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (el) { matched.push({ sel: sel, el: el }); });
        });
        if (matched.length > 0) {
          var anyReady = matched.some(function (item) {
            return isVisible(item.el) && !item.el.disabled && item.el.getAttribute("aria-disabled") !== "true";
          });
          if (!anyReady) {
            violations.push({
              rule: "LEDGER_" + tb.id + "_PRIMARY_ENABLED",
              selector: matched[0].sel,
              message: tb.id + " 违背主动作可点墓碑（主入口不可见或被 disabled 锁死）：" + matched[0].sel
            });
          }
        }
      } else if (tb.verb === "form_novalidate") {
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (el) {
            if (el.tagName === "FORM" && !el.noValidate) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_FORM_NOVALIDATE",
                selector: sel,
                message: tb.id + " 违背防原生截胡墓碑（表单未声明 novalidate）：" + sel
              });
            }
          });
        });
      } else if (tb.verb === "prompt_guard") {
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (el) {
            var txt = (el.textContent || el.innerText || "").trim();
            if (!txt) return;
            if (RAW_SECRET_RE.test(txt)) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_PROMPT_SECRET_LEAK",
                selector: sel,
                message: tb.id + " 违背零明文红线（AI 提示词中包含疑似密钥或密码明文）：" + sel
              });
            }
            if (!PROMPT_NEG_GUARD_RE.test(txt)) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_PROMPT_GUARD",
                selector: sel,
                message: tb.id + " 违背 AI 安全边界墓碑（提示词缺少禁明文凭据负向护栏）：" + sel
              });
            }
          });
        });
      } else if (tb.verb === "single_stroke_border") {
        sels.forEach(function (sel) {
          document.querySelectorAll(sel).forEach(function (container) {
            container.querySelectorAll("button, .btn, [role='button']").forEach(function (btn) {
              if (btn === container || btn.closest("template")) return;
              var cs = window.getComputedStyle(btn);
              var sides = [
                [parseFloat(cs.borderTopWidth || "0"), cs.borderTopStyle],
                [parseFloat(cs.borderRightWidth || "0"), cs.borderRightStyle],
                [parseFloat(cs.borderBottomWidth || "0"), cs.borderBottomStyle],
                [parseFloat(cs.borderLeftWidth || "0"), cs.borderLeftStyle]
              ];
              var maxW = 0;
              sides.forEach(function (s) {
                if (s[1] && s[1] !== "none" && s[0] > maxW) maxW = s[0];
              });
              if (maxW > 0.2) {
                violations.push({
                  rule: "LEDGER_" + tb.id + "_SINGLE_STROKE_BORDER",
                  selector: sel,
                  message: tb.id + " 违背单闭合边框墓碑（有边框容器内子按钮存在多余显式边框 " + (Math.round(maxW * 100) / 100) + "px）：" + cssPath(btn)
                });
              }
            });
          });
        });
      } else if (tb.verb === "dirty_input_pinned") {
        for (var si = 0; si < sels.length; si += 1) {
          var sel = sels[si];
          var els = Array.prototype.slice.call(document.querySelectorAll(sel));
          for (var ei = 0; ei < els.length; ei += 1) {
            var el = els[ei];
            if (!el || (el.tagName !== "INPUT" && el.tagName !== "TEXTAREA")) continue;
            var origVal = el.value;
            var origDirty = el.getAttribute("data-user-dirty");
            var hadHasVal = Boolean(el.classList && el.classList.contains("has-val"));
            var probeVal = el.type === "number" ? "91" : "203.0.113.199";
            el.value = probeVal;
            el.dispatchEvent(new Event("input", { bubbles: true }));
            if (typeof el.blur === "function") el.blur();
            window.dispatchEvent(new CustomEvent("ux:background-sync"));
            if (typeof window.refreshState === "function") {
              try { window.refreshState(); } catch (_) {}
            }
            await new Promise(function (r) { setTimeout(r, 75); });
            if (el.value !== probeVal) {
              violations.push({
                rule: "LEDGER_" + tb.id + "_DIRTY_INPUT_CLOBBERED",
                selector: sel,
                message: tb.id + " 违背用户手改硬锁墓碑（后台同步覆写了用户输入值）：" + sel
              });
            }
            el.value = origVal;
            if (origDirty === null) el.removeAttribute("data-user-dirty");
            else el.setAttribute("data-user-dirty", origDirty);
            if (el.classList) {
              if (hadHasVal) el.classList.add("has-val");
              else el.classList.remove("has-val");
            }
            try {
              if (typeof sessionStorage !== "undefined" && sessionStorage.getItem("ownline_draft_other_ip") === probeVal) {
                if (origVal) sessionStorage.setItem("ownline_draft_other_ip", origVal);
                else sessionStorage.removeItem("ownline_draft_other_ip");
              }
            } catch (_) {}
          }
        }
      }
    }
    return violations;
  }

  window.__UX_GUARD__ = {
    state: state,
    snapshot: snapshotVisible,
    diff: diffSnapshots,
    checkTombstones: checkTombstones
  };
})();
