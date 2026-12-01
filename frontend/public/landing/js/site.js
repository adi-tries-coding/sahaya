/* ==========================================================================
   Pryce — scroll engine and components.

   Mechanics follow era-residence.com as measured in docs/ERA-SCROLL-MAP.md
   (pryce repo). Rules that are deliberately ours:
     1. No smooth-scroll library. Every scrub is `scrub: true`, locked 1:1 to
        the native scroll the reader is actually doing.
     2. Nothing that clips (the footer squeeze, the arch) ever clips text.
     3. Smoothness first: the opening curtain runs on the compositor, scroll
        handlers read cached geometry, full-screen effects move by transform
        (never a per-frame clip-path repaint), and no image is revealed before
        it has decoded.

   Components (menu, modals, tabs, slider, accordion, pins, videos) work
   without GSAP; only the scroll choreography needs it.
   ========================================================================== */
(function () {
  "use strict";

  var html = document.documentElement;
  var body = document.body;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var hasGsap = !!(window.gsap && window.ScrollTrigger);
  var hasSplit = hasGsap && !!window.SplitText;
  /* if the head failsafe already settled the page as static (the library arrived late),
     stay static: switching a page the reader is already reading into scroll stages is worse */
  var live = hasGsap && !reduce && !html.classList.contains("static");
  var fine = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function pad(n) { return String(n).padStart(2, "0"); }
  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function noop() {}
  var vh = function () { return window.innerHeight; };
  var vw = function () { return window.innerWidth; };

  if (hasGsap) {
    gsap.registerPlugin(ScrollTrigger);
    /* "load" is left out on purpose: its refresh used to land in the middle of the opening
       curtain and stall it. The page refreshes on load itself, once the curtain is up. */
    ScrollTrigger.config({ autoRefreshEvents: "visibilitychange,DOMContentLoaded,resize", ignoreMobileResize: true });
  }
  if (hasSplit) gsap.registerPlugin(SplitText);

  if (live) {
    html.classList.add("live");
  } else {
    html.classList.remove("motion");
    html.classList.add("static");
  }

  /* ------------------------------------------------------------------------
     Resize work runs once per settled resize, not on every event.
     ------------------------------------------------------------------------ */
  var resizeFns = [], resizeTimer = 0;
  function onResize(fn) { resizeFns.push(fn); }
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { resizeFns.forEach(function (fn) { fn(); }); }, 120);
  });

  /* ScrollTrigger refreshes are held while the curtain is up, then flushed once. */
  var curtainUp = false, refreshPending = false, refreshTimer = 0;
  function refreshSoon(ms) {
    if (!hasGsap) { measure(); return; }
    if (curtainUp) { refreshPending = true; return; }
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(function () { ScrollTrigger.refresh(); }, ms || 120);
  }

  /* ------------------------------------------------------------------------
     Anchors: an instant jump. Smooth anchor scrolling was part of what the
     founder described as "extremely slow" in an earlier build.
     ------------------------------------------------------------------------ */
  function jumpTo(hash) {
    var t = hash && hash.length > 1 ? document.getElementById(hash.slice(1)) : null;
    if (!t) return;
    var y = t.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: hash === "#top" ? 0 : y, behavior: "instant" });
    t.setAttribute("tabindex", "-1");
    t.focus({ preventScroll: true });
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest('a[href^="#"]');
    if (!a || a.hasAttribute("data-menu-link") || a.hasAttribute("data-cta-close")) return;
    e.preventDefault();
    jumpTo(a.getAttribute("href"));
  });

  /* ------------------------------------------------------------------------
     Geometry, measured once per layout change — never inside the scroll loop.
     Each fixed piece takes the tone of whatever is under IT; an arch only
     counts below its curve, and above it shows its own corner ground.
     ------------------------------------------------------------------------ */
  var fxEls = $$("[data-fx-el]");
  var blocks = $$("main > [data-theme], main > .marq, footer[data-theme]");
  var dark = { ink: 1, umber: 1, photo: 1 };
  var menuOpen = false;
  var foot = $(".foot");
  var geo = { blocks: [], fx: [], foot: Infinity, max: 1, ry: 120 };

  function measure() {
    var sy = window.scrollY;
    geo.ry = clamp(vw() * 0.24, 120, 400); /* the arch radius, computed like the CSS clamp() */
    geo.blocks = blocks.map(function (b) {
      var r = b.getBoundingClientRect();
      var arch = b.classList.contains("arch");
      var s = arch ? $(".arch_shape", b).getBoundingClientRect() : null;
      return {
        id: b.id, top: r.top + sy, bottom: r.bottom + sy, tone: b.getAttribute("data-theme"),
        corner: b.getAttribute("data-corner"), arch: arch,
        left: s ? s.left : 0, width: s ? s.width : 0, shapeTop: s ? s.top + sy : 0
      };
    });
    geo.fx = fxEls.map(function (el) {
      var r = el.getBoundingClientRect();
      return { el: el, x: r.left + r.width / 2, y: r.top + r.height / 2, on: el.getAttribute("data-on") };
    });
    geo.foot = foot ? foot.getBoundingClientRect().top + sy : Infinity;
    geo.max = Math.max(1, document.documentElement.scrollHeight - vh());
    frame();
  }
  onResize(measure);
  if (hasGsap) ScrollTrigger.addEventListener("refresh", measure);

  function toneAt(x, docY) {
    var hit = "photo";
    for (var i = 0; i < geo.blocks.length; i++) {
      var b = geo.blocks[i];
      if (docY < b.top || docY >= b.bottom) continue;
      var tone = b.tone;
      if (b.arch) {
        var half = b.width / 2;
        var dx = Math.abs(x - (b.left + half)) / half;
        var curveTop = dx >= 1 ? Infinity : b.shapeTop + geo.ry * (1 - Math.sqrt(1 - dx * dx));
        if (docY < curveTop) {
          if (!b.corner) continue;
          tone = b.corner;
        }
      }
      hit = tone; /* later blocks paint over earlier ones */
    }
    return hit;
  }

  var sDown = $("[data-sdown]");
  /* how fast and which way the page is moving: written once a frame by frame(),
     read by the emblem, the marquees and the leaning photographs */
  var vel = { px: 0, dir: 1, eased: 0 };
  var velPrev = window.scrollY;
  var fxBar = $(".fx"), lastY = window.scrollY, lastArrow = -1;

  function frame() {
    var sy = window.scrollY;
    /* the page's single scroll read, shared with everything velocity-driven */
    var d = sy - velPrev;
    velPrev = sy;
    if (d) vel.dir = d > 0 ? 1 : -1;
    vel.px = d;
    /* furniture tone: reads cached numbers, writes only what changed */
    for (var i = 0; i < geo.fx.length; i++) {
      var f = geo.fx[i];
      var on = menuOpen ? "dark" : (dark[toneAt(f.x, sy + f.y)] ? "dark" : "light");
      if (on !== f.on) { f.on = on; f.el.setAttribute("data-on", on); }
    }
    /* the arrow leaves as the footer arrives; on a phone it is a first-screen hint only */
    var o = clamp((geo.foot - sy - vh() * 0.5) / (vh() * 0.5), 0, 1);
    if (vw() <= 760) o = Math.min(o, clamp(1 - sy / (vh() * 0.6), 0, 1));
    o = Math.round(o * 100) / 100;
    if (sDown && o !== lastArrow) { lastArrow = o; sDown.style.opacity = String(o); }
    /* narrow screens: the roundel and Menu step aside while scrolling down */
    if (fxBar) {
      if (vw() > 760 || menuOpen || sy < vh() * 0.4) fxBar.classList.remove("is-tucked");
      else if (sy > lastY + 4) fxBar.classList.add("is-tucked");
      else if (sy < lastY - 4) fxBar.classList.remove("is-tucked");
    }
    lastY = sy;
  }

  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; frame(); });
  }, { passive: true });

  /* ------------------------------------------------------------------------
     Images: each section's pictures start loading a screen and a half before
     it arrives, and reveals wait for decode — so a wipe never uncovers an
     empty box.
     ------------------------------------------------------------------------ */
  function mediaReady(m, ms) {
    if (!m) return Promise.resolve();
    var done;
    if (m.tagName === "VIDEO") {
      /* nothing has asked this one to load, so waiting on it only spends the
         timeout and holds its reveal closed */
      if (m.preload === "none" && m.readyState === 0) return Promise.resolve();
      done = m.readyState >= 2 ? Promise.resolve() : new Promise(function (r) {
        m.addEventListener("loadeddata", r, { once: true });
        m.addEventListener("error", r, { once: true });
      });
    } else {
      if (m.loading === "lazy") m.loading = "eager";
      done = (m.complete ? Promise.resolve() : new Promise(function (r) {
        m.addEventListener("load", r, { once: true });
        m.addEventListener("error", r, { once: true });
      })).then(function () { return m.decode ? m.decode().catch(noop) : null; });
    }
    return Promise.race([done, wait(ms || 1400)]);
  }
  if ("IntersectionObserver" in window) {
    /* A section's media is warmed a screen and a bit out, one item per frame.
       Deliberately modest: an earlier version pulled every video down and
       brought all four decoders up while the reader was still on the hero,
       which is the wrong place to spend several megabytes. */
    var queue = [];
    var draining = false;
    function drain() {
      draining = true;
      var budget = 1;
      while (queue.length && budget--) {
        queue.shift().loading = "eager";
      }
      if (queue.length) requestAnimationFrame(drain);
      else draining = false;
    }
    var near = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        /* pictures only. A video told to preload and then paused before it has
           loaded leaves an aborted request behind; the loops start themselves
           when their own slot is on screen. */
        $$('img[loading="lazy"]', en.target).forEach(function (m) { queue.push(m); });
        near.unobserve(en.target);
      });
      if (!draining && queue.length) requestAnimationFrame(drain);
    }, { rootMargin: "120% 0px 120% 0px" });
    $$("main > section, footer").forEach(function (s) { near.observe(s); });
  }

  /* ------------------------------------------------------------------------
     Videos: play only on screen, and never behind copy.
     ------------------------------------------------------------------------ */
  var videos = $$("video");
  function tryPlay(v) {
    if (reduce) return;
    if (v.preload !== "auto") v.preload = "auto";
    var p = v.play();
    if (p && p.catch) p.catch(noop);
  }
  if ("IntersectionObserver" in window) {
    var vio = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var v = en.target, slot = v.closest("[data-check-img]");
        if (slot && !slot.classList.contains("is-on")) { v.pause(); return; }
        if (en.isIntersecting) tryPlay(v); else v.pause();
      });
    }, { rootMargin: "120px 0px" });
    videos.forEach(function (v) { vio.observe(v); });
  }

  /* ------------------------------------------------------------------------
     Dialogs: menu, call to action, legal. Native <dialog> gives the focus
     trap, Escape and the inert page; we add the animated exit.
     ------------------------------------------------------------------------ */
  function openDialog(d) {
    if (!d || d.open) return;
    smoothPause(true);
    d.showModal();
    requestAnimationFrame(function () { requestAnimationFrame(function () { d.classList.add("is-open"); }); });
  }
  function closeDialog(d, ms, after) {
    if (!d || !d.open) { if (after) after(); return; }
    d.classList.remove("is-open");
    setTimeout(function () {
      d.close();
      if (!$("dialog[open]") && !curtainUp) smoothPause(false);
      if (after) after();
    }, reduce ? 0 : ms);
  }
  function wireDialog(d, ms) {
    d.addEventListener("cancel", function (e) { e.preventDefault(); closeDialog(d, ms); });
    d.addEventListener("click", function (e) { if (e.target === d) closeDialog(d, ms); });
  }

  var menu = $("[data-menu]");
  var menuBtn = $("[data-menu-open]");
  if (menu && menuBtn) {
    wireDialog(menu, 700);
    menu.addEventListener("close", function () { menuOpen = false; menuBtn.setAttribute("aria-expanded", "false"); frame(); });
    menuBtn.setAttribute("aria-expanded", "false");
    menuBtn.addEventListener("click", function () {
      menuOpen = true; menuBtn.setAttribute("aria-expanded", "true"); frame();
      openDialog(menu);
    });
    $("[data-menu-close]").addEventListener("click", function () { closeDialog(menu, 700); });
    $$("[data-menu-link]").forEach(function (a) {
      a.addEventListener("click", function (e) {
        e.preventDefault();
        var h = a.getAttribute("href");
        closeDialog(menu, 600, function () { jumpTo(h); });
      });
    });
  }

  var cta = $("[data-cta]");
  if (cta) wireDialog(cta, 450);
  var appUrl = body.getAttribute("data-app-url") || window.PRYCE_APP_URL;  // the hosted copy has no body attribute to carry it
  $$("[data-app-link]").forEach(function (a) { if (appUrl) a.href = appUrl; });
  /* ------------------------------------------------------------------------
     The account form, on this page.

     Clerk is the API behind these fields, never the interface. Its own mounted
     components kept handing the reader to its hosted page whenever a step could
     not be completed in place — bot check, an existing session, a routing prop
     read in the wrong order — and each of those was a separate round of
     chasing. Driving the API directly removes the whole class: there is no
     component to route, so nothing can navigate. The single exception is
     Google, which has to leave by its nature.

     Clerk is fetched only when this panel is opened, so a visit that never asks
     for an account contacts nobody but this server.
     ------------------------------------------------------------------------ */
  /* ONE HOST, OR TWO SIGN-INS.
     Cookies ignore the port but not the hostname, so a session started on
     127.0.0.1:5500 sets its cookies on `127.0.0.1` and the app on
     localhost:3000 never sees them — the reader signs in twice, once on each
     spelling of the same machine. Anyone who arrives on the numeric address is
     moved to the named one before Clerk is ever loaded. */
  (function oneHost() {
    var app = document.body.getAttribute("data-app-url") || "";
    if (location.hostname !== "127.0.0.1" || app.indexOf("//localhost") < 0) return;
    location.replace(location.href.replace("//127.0.0.1", "//localhost"));
  })();

  /* Sahaya accounts live in the app at /signup and /login. This page does not load Clerk. */
  var authBox = $("[data-auth]");
  var authLoading = null, authMode = "up";

  function afForm(which) { return $('[data-af="' + which + '"]'); }
  function afShow(which) {
    ["up", "code", "in"].forEach(function (k) {
      var f = afForm(k);
      if (f) f.hidden = k !== which;
    });
    var who = $("[data-auth-who]"), tabs = $(".auth_tabs");
    if (who) who.hidden = which !== "who";
    if (tabs) tabs.hidden = which === "who" || which === "code";
  }
  function afErr(which, message) {
    var f = afForm(which);
    if (!f) return;
    var el = $("[data-af-err]", f);
    if (!el) return;
    el.hidden = !message;
    el.textContent = message || "";
  }
  function afBusy(which, on) {
    var f = afForm(which);
    if (!f) return;
    var go = $(".af_go", f);
    if (go) { go.disabled = !!on; go.dataset.label = go.dataset.label || go.textContent; go.textContent = on ? "Working…" : go.dataset.label; }
  }
  /* Clerk's errors arrive as a list; the long message is the one written for a reader */
  function afMessage(e) {
    var first = e && e.errors && e.errors[0];
    return (first && (first.longMessage || first.message)) || (e && e.message) || "Something went wrong. Try again.";
  }

  function afSignedIn() {
    var u = window.Clerk && window.Clerk.user;
    if (!u) return false;
    var mail = $("[data-auth-email]");
    var addr = (u.primaryEmailAddress || {}).emailAddress ||
               ((u.emailAddresses && u.emailAddresses[0]) || {}).emailAddress || "";
    if (mail) mail.textContent = addr;
    afShow("who");
    return true;
  }

  /* Signing in on the marketing page and then being left on the marketing page
     is only half an answer: the reason to sign in is the app. */
  function afToApp() {
    var url = document.body.getAttribute("data-app-url");
    if (!url) return;
    var link = $(".auth_go");
    if (link) link.setAttribute("href", url);
    window.location.assign(url);
  }

  function afFinish(sessionId) {
    return window.Clerk.setActive({ session: sessionId }).then(function () {
      afSignedIn();
      /* a moment to read who you are, then through to the app */
      var hint = $(".auth_hint");
      if (hint) hint.textContent = "Taking you to the app…";
      setTimeout(afToApp, 1200);
    });
  }

  /* --- create an account --------------------------------------------------- */
  var afPending = null;
  function afCreate(email, password) {
    afErr("up", "");
    afBusy("up", true);
    return window.Clerk.client.signUp.create({ emailAddress: email, password: password })
      .then(function (su) {
        afPending = email;
        if (su.status === "complete") return afFinish(su.createdSessionId);
        return su.prepareEmailAddressVerification({ strategy: "email_code" }).then(function () {
          afCodeKind = "signup";
          afToCode(email, "");
        });
      })
      .catch(function (e) { afErr("up", afMessage(e)); })
      .then(function () { afBusy("up", false); });
  }

  function afVerify(code, newPassword) {
    afErr("code", "");
    afBusy("code", true);
    var done = function (res) {
      if (res && res.status === "complete") return afFinish(res.createdSessionId);
      afErr("code", "That code did not finish it. Try again, or send a new one.");
    };
    var run;
    if (afCodeKind === "signup") {
      run = window.Clerk.client.signUp.attemptEmailAddressVerification({ code: code });
    } else if (afCodeKind === "reset") {
      if (!newPassword || newPassword.length < 8) {
        afBusy("code", false);
        return afErr("code", "Choose a new password of at least eight characters.");
      }
      run = window.Clerk.client.signIn.attemptFirstFactor({
        strategy: "reset_password_email_code", code: code, password: newPassword
      });
    } else if (afCodeKind === "totp") {
      run = window.Clerk.client.signIn.attemptSecondFactor({ strategy: "totp", code: code });
    } else if (afCodeKind === "second") {
      run = window.Clerk.client.signIn.attemptSecondFactor({ strategy: afSecondStrategy, code: code });
    } else {
      run = window.Clerk.client.signIn.attemptFirstFactor({ strategy: "email_code", code: code });
    }
    return run.then(done)
      .catch(function (e) { afErr("code", afMessage(e)); })
      .then(function () { afBusy("code", false); });
  }

  /* --- sign in ------------------------------------------------------------- */
  /* what the code form is currently for, and which address it belongs to */
  var afCodeKind = "signup", afEmailId = null;

  function afEmailFactorId(si, strategy) {
    var f = (si.supportedFirstFactors || []).filter(function (x) { return x.strategy === strategy; })[0];
    return f && f.emailAddressId;
  }

  /* The code step serves four different errands, and each one has its own
     sentence, its own fields and its own idea of what "send it again" means.
     Saying "we emailed you a code" in front of an authenticator app — and
     showing a new-password box to someone who only wanted to sign in — is how
     this step went wrong. */
  var AF_STEP = {
    signup: { lead: function (e) { return "We have sent a six-digit code to " + e + "."; }, resend: true, newpass: false },
    signin: { lead: function (e) { return "We have sent a six-digit code to " + e + "."; }, resend: true, newpass: false },
    reset:  { lead: function (e) { return "We have sent a reset code to " + e + ". Choose a new password below."; }, resend: true, newpass: true },
    totp:   { lead: function () { return "Enter the current code from your authenticator app."; }, resend: false, newpass: false },
    second: { lead: function (e) { return "We have sent a six-digit code to " + e + "."; }, resend: true, newpass: false }
  };
  function afToCode(email, note) {
    var step = AF_STEP[afCodeKind] || AF_STEP.signin;
    var lead = $("[data-af-lead]");
    if (lead) lead.textContent = step.lead(email);
    var np = $("[data-af-newpass]");
    if (np) np.hidden = !step.newpass;
    var again = $("[data-af-resend]");
    if (again) again.hidden = !step.resend;
    var code = $('[data-af="code"] input[name=code]');
    if (code) code.value = "";
    afShow("code");
    afErr("code", note || "");
  }

  function afSignIn(email, password) {
    afErr("in", "");
    afBusy("in", true);
    return window.Clerk.client.signIn.create({ identifier: email })
      .then(function (si) {
        afPending = email;
        afEmailId = afEmailFactorId(si, "email_code") || afEmailFactorId(si, "reset_password_email_code");
        return si.attemptFirstFactor({ strategy: "password", password: password });
      })
      .then(function (si) {
        if (si.status === "complete") return afFinish(si.createdSessionId);
        if (si.status === "needs_second_factor") return afSecond(si, email);
        afErr("in", "That did not finish the sign-in. Try the code instead.");
      })
      .catch(function (e) { afErr("in", afMessage(e)); })
      .then(function () { afBusy("in", false); });
  }

  /* An authenticator app already holds its code; a phone or an email has to be
     asked for one. Getting this wrong is why no code arrived. */
  function afSecond(si, email) {
    var factors = si.supportedSecondFactors || [];
    var totp = factors.filter(function (f) { return f.strategy === "totp"; })[0];
    if (totp || !factors.length) {
      afCodeKind = "totp";
      afToCode(email, "");
      return;
    }
    var f = factors[0];
    afCodeKind = "second";
    afSecondStrategy = f.strategy;
    return si.prepareSecondFactor({ strategy: f.strategy, phoneNumberId: f.phoneNumberId })
      .then(function () { afToCode(f.safeIdentifier || email, ""); })
      .catch(function (e) { afErr("in", afMessage(e)); });
  }
  var afSecondStrategy = "phone_code";

  /* --- the other two ways in: a code by email, or a reset ------------------- */
  function afWay(strategy) {
    var f = afForm("in");
    var email = ((f.querySelector("input[name=email]") || {}).value || "").trim();
    if (!email) return afErr("in", "Type your email address first.");
    afErr("in", "");
    afBusy("in", true);
    return window.Clerk.client.signIn.create({ identifier: email })
      .then(function (si) {
        var id = afEmailFactorId(si, strategy);
        if (!id) throw new Error("This account cannot use that method.");
        afPending = email;
        afEmailId = id;
        return si.prepareFirstFactor({ strategy: strategy, emailAddressId: id });
      })
      .then(function () {
        afCodeKind = strategy === "reset_password_email_code" ? "reset" : "signin";
        afToCode(email, "");
      })
      .catch(function (e) { afErr("in", afMessage(e)); })
      .then(function () { afBusy("in", false); });
  }

  function afGoogle(which) {
    var here = location.origin + location.pathname;
    afErr(which, "");
    var res = which === "in" ? window.Clerk.client.signIn : window.Clerk.client.signUp;
    try {
      res.authenticateWithRedirect({
        strategy: "oauth_google",
        redirectUrl: here,
        redirectUrlComplete: here
      });
    } catch (e) { afErr(which, afMessage(e)); }
  }

  /* --- wiring -------------------------------------------------------------- */
  ["up", "in"].forEach(function (which) {
    var f = afForm(which);
    if (!f) return;
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!window.Clerk) return;
      var email = (f.querySelector("input[name=email]") || {}).value || "";
      var pass = (f.querySelector("input[name=password]") || {}).value || "";
      if (!email || !pass) return afErr(which, "Both fields are needed.");
      if (which === "up") afCreate(email.trim(), pass);
      else afSignIn(email.trim(), pass);
    });
    var g = $("[data-af-google]", f);
    if (g) g.addEventListener("click", function () { if (window.Clerk) afGoogle(which); });
  });

  var codeForm = afForm("code");
  if (codeForm) {
    codeForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var code = (codeForm.querySelector("input[name=code]") || {}).value || "";
      var np = (codeForm.querySelector("input[name=newpassword]") || {}).value || "";
      if (code.length < 4) return afErr("code", "Enter the six-digit code.");
      afVerify(code.trim(), np);
    });
    var again = $("[data-af-resend]", codeForm);
    if (again) again.addEventListener("click", function () {
      var send;
      if (afCodeKind === "totp") {
        return afErr("code", "Your authenticator app makes a new code every thirty seconds.");
      }
      if (afCodeKind === "signup") {
        send = window.Clerk.client.signUp.prepareEmailAddressVerification({ strategy: "email_code" });
      } else if (afCodeKind === "second") {
        send = window.Clerk.client.signIn.prepareSecondFactor({ strategy: afSecondStrategy });
      } else {
        send = window.Clerk.client.signIn.prepareFirstFactor({
          strategy: afCodeKind === "reset" ? "reset_password_email_code" : "email_code",
          emailAddressId: afEmailId
        });
      }
      send.then(function () { afErr("code", "Sent again."); })
          .catch(function (e) { afErr("code", afMessage(e)); });
    });
  }

  var back = $("[data-af-back]");
  if (back) back.addEventListener("click", function () { afShow(authMode); });

  $$("[data-af-way]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (window.Clerk) afWay(b.getAttribute("data-af-way"));
    });
  });

  $$("[data-auth-signout]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!window.Clerk) return;
      window.Clerk.signOut().then(function () { afShow(authMode); });
    });
  });

  $$("[data-auth-mode]").forEach(function (b) {
    b.addEventListener("click", function () {
      authMode = b.getAttribute("data-auth-mode");
      $$("[data-auth-mode]").forEach(function (o) {
        var on = o === b;
        o.classList.toggle("is-on", on);
        o.setAttribute("aria-selected", on ? "true" : "false");
      });
      if (!afSignedIn()) afShow(authMode);
    });
  });

  function authFallback() {
    var link = $("[data-auth-fallback]");
    if (link) link.hidden = false;
    ["up", "in"].forEach(function (k) { afErr(k, "The account service could not be reached. Use the link below."); });
  }

  function authLoad() {
    return Promise.resolve(false);
  }

  $$("[data-cta-open]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (!cta) return;
      authLoad();
      if (menu && menu.open) closeDialog(menu, 600, function () { openDialog(cta); });
      else openDialog(cta);
    });
  });
  $$("[data-cta-close]").forEach(function (b) {
    b.addEventListener("click", function (e) {
      var h = b.getAttribute("href");
      if (h) e.preventDefault();
      closeDialog(cta, 450, function () { if (h) jumpTo(h); });
    });
  });

  var legal = $("[data-legal]");
  if (legal) {
    wireDialog(legal, 450);
    $$("[data-legal-open]").forEach(function (b) { b.addEventListener("click", function () { openDialog(legal); }); });
    var legalClose = $("[data-legal-close]");
    if (legalClose) legalClose.addEventListener("click", function () { closeDialog(legal, 450); });
  }

  /* ------------------------------------------------------------------------
     Tabs with a highlight bar that slides to the active tab.
     ------------------------------------------------------------------------ */
  $$("[data-tabs]").forEach(function (root) {
    var tabs = $$("[data-tab]", root);
    var panels = $$("[data-tabpanel]", root);
    var hl = $("[data-tab-hl]", root);
    var list = hl.parentElement;
    function moveHl() {
      var t = tabs.filter(function (x) { return x.getAttribute("aria-selected") === "true"; })[0];
      if (!t) return;
      hl.style.width = t.offsetWidth + "px";
      hl.style.transform = "translateX(" + (t.offsetLeft - list.scrollLeft) + "px)";
    }
    function select(i, focus) {
      tabs.forEach(function (t, j) {
        var on = i === j;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        panels[j].hidden = !on;
      });
      if (focus) tabs[i].focus();
      moveHl();
      if (live) gsap.fromTo(panels[i].children, { y: 18, opacity: 0 }, { y: 0, opacity: 1, duration: .6, ease: "power3.out", stagger: .05 });
      refreshSoon();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { select(i); });
      t.addEventListener("keydown", function (e) {
        var k = e.key, n = tabs.length;
        if (k === "ArrowRight") { e.preventDefault(); select((i + 1) % n, true); }
        else if (k === "ArrowLeft") { e.preventDefault(); select((i - 1 + n) % n, true); }
        else if (k === "Home") { e.preventDefault(); select(0, true); }
        else if (k === "End") { e.preventDefault(); select(n - 1, true); }
      });
    });
    list.addEventListener("scroll", moveHl, { passive: true });
    onResize(moveHl);
    if (document.fonts) document.fonts.ready.then(moveHl);
    moveHl();
  });

  /* ------------------------------------------------------------------------
     Pins that open tips.
     ------------------------------------------------------------------------ */
  $$(".pins").forEach(function (root) {
    var pins = $$("[data-tip-open]", root);
    var openPin = null;
    function close() {
      if (!openPin) return;
      document.getElementById(openPin.getAttribute("data-tip-open")).hidden = true;
      openPin.setAttribute("aria-expanded", "false");
      openPin = null;
    }
    pins.forEach(function (p) {
      var id = p.getAttribute("data-tip-open");
      p.setAttribute("aria-expanded", "false");
      p.setAttribute("aria-controls", id);
      p.addEventListener("click", function (e) {
        e.stopPropagation();
        var was = openPin === p;
        close();
        if (was) return;
        var tip = document.getElementById(id);
        tip.hidden = false;
        var R = root.getBoundingClientRect(), P = p.getBoundingClientRect();
        var px = P.left - R.left + P.width / 2, py = P.top - R.top + P.height / 2;
        var tw = tip.offsetWidth, th = tip.offsetHeight;
        var left = px + 30 + tw > R.width ? px - 30 - tw : px + 30;
        tip.style.left = clamp(left, 8, R.width - tw - 8) + "px";
        tip.style.top = clamp(py - th / 2, 8, R.height - th - 8) + "px";
        p.setAttribute("aria-expanded", "true");
        openPin = p;
        if (live) gsap.fromTo(tip, { y: 12, opacity: 0 }, { y: 0, opacity: 1, duration: .45, ease: "power3.out" });
      });
    });
    $$("[data-tip-close]", root).forEach(function (b) {
      b.addEventListener("click", function () { var p = openPin; close(); if (p) p.focus(); });
    });
    document.addEventListener("click", function (e) { if (openPin && !e.target.closest(".tip")) close(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && openPin) { var p = openPin; close(); p.focus(); } });
  });

  /* ------------------------------------------------------------------------
     Accordion. Height changes move everything below, so geometry and the
     scroll triggers are re-measured when each transition finishes.
     ------------------------------------------------------------------------ */
  $$("[data-acc]").forEach(function (item) {
    var btn = $(".acc_btn", item);
    btn.addEventListener("click", function () {
      var open = !item.classList.contains("is-open");
      item.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      refreshSoon(reduce ? 50 : 700);
    });
  });

  /* ------------------------------------------------------------------------
     Slider: previous, next, current and next number, a progress line.
     ------------------------------------------------------------------------ */
  $$("[data-slider]").forEach(function (root) {
    var slides = $$("[data-slide]", root);
    var n = slides.length, cur = 0, busy = false;
    var curEl = $("[data-cur]", root), nextEl = $("[data-next-num]", root), prog = $("[data-prog]", root), liveEl = $("[data-live]", root);
    var jumps = $$("[data-goto]", root);
    function paint() {
      jumps.forEach(function (b, i) { b.classList.toggle("is-on", i === cur); });
      curEl.textContent = pad(cur + 1);
      nextEl.textContent = pad(n);   /* the count, not the next index: 01 of 04 reads as progress */
      prog.style.transform = "scaleX(" + (cur + 1) / n + ")";
    }
    function go(i, dir) {
      if (busy || i === cur) return;
      var from = slides[cur], to = slides[i];
      cur = i; paint();
      liveEl.textContent = "Slide " + (i + 1) + " of " + n + ": " + $(".d3", to).textContent;
      var pic = $("img", to);
      mediaReady(pic, 600); /* start decoding the incoming picture straight away */
      if (!live) { from.classList.remove("is-active"); to.classList.add("is-active"); return; }
      busy = true;
      var img = $(".slide_img", to);
      to.classList.add("is-active");
      gsap.set(to, { zIndex: 2 }); gsap.set(from, { zIndex: 1 });
      var tl = gsap.timeline({ onComplete: function () { from.classList.remove("is-active"); gsap.set([from, to], { clearProps: "zIndex" }); busy = false; } });
      tl.fromTo(img, { clipPath: dir > 0 ? "inset(0% 0% 0% 100%)" : "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 1, ease: "power3.inOut" }, 0)
        .fromTo(pic, { scale: 1.3 }, { scale: 1, duration: 1.4, ease: "power3.out" }, 0)
        .fromTo(to.querySelectorAll(".d3, .txt"), { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: .7, ease: "power3.out", stagger: .06 }, .35)
        .to(from.querySelectorAll(".d3, .txt"), { y: -16, opacity: 0, duration: .35, ease: "power2.in" }, 0)
        .set(from.querySelectorAll(".d3, .txt"), { clearProps: "all" });
    }
    jumps.forEach(function (b, i) { b.addEventListener("click", function () { go(i, i > cur ? 1 : -1); }); });
    $("[data-next]", root).addEventListener("click", function () { go((cur + 1) % n, 1); });
    $("[data-prev]", root).addEventListener("click", function () { go((cur - 1 + n) % n, -1); });
    root.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") go((cur + 1) % n, 1);
      if (e.key === "ArrowLeft") go((cur - 1 + n) % n, -1);
    });
    var sx = null;
    var view = $(".slider_view", root);
    view.addEventListener("pointerdown", function (e) { sx = e.clientX; });
    view.addEventListener("pointerup", function (e) {
      if (sx === null) return;
      var d = e.clientX - sx; sx = null;
      if (Math.abs(d) > 40) { if (d < 0) go((cur + 1) % n, 1); else go((cur - 1 + n) % n, -1); }
    });
    paint();
  });

  /* ------------------------------------------------------------------------
     Text fitted to its width: the closing wordmark, and the giant title.
     Both need no GSAP, so the static page is fitted too.
     ------------------------------------------------------------------------ */
  function textWidth(el) {
    var s = document.createElement("span");
    s.textContent = el.textContent;
    s.style.cssText = "position:absolute;visibility:hidden;white-space:nowrap;font:inherit;letter-spacing:inherit;text-transform:inherit";
    el.appendChild(s);
    var w = s.getBoundingClientRect().width;
    el.removeChild(s);
    return w;
  }
  var fits = $$("[data-fit]");
  function fit() {
    fits.forEach(function (el) {
      var cs = getComputedStyle(el);
      /* measure the parent: at the 100px probe size the word itself can widen its own grid track */
      var avail = el.parentElement.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      el.style.fontSize = "100px";
      var w = textWidth(el);
      /* capped by height too, so the footer still fits one screen and clears the furniture */
      if (w > 0) el.style.fontSize = Math.floor(Math.min(100 * avail / w * 0.995, vh() * 0.34)) + "px";
    });
  }
  var giant = $(".giant"), giantLines = giant ? $$("[data-giant]", giant) : [];
  function fitGiant() {
    if (!giant) return;
    giant.style.fontSize = "100px";
    var cs = getComputedStyle(giant);
    var inner = giant.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    var size = Infinity;
    giantLines.forEach(function (l) {
      var w = textWidth(l);
      if (w > 0) size = Math.min(size, 100 * (inner - (parseFloat(getComputedStyle(l).paddingLeft) || 0)) / w);
    });
    if (size !== Infinity) giant.style.fontSize = Math.floor(Math.min(size * 0.985, 260)) + "px";
  }
  function fitAll() { fit(); fitGiant(); }
  fitAll();
  onResize(fitAll);
  if (document.fonts) document.fonts.ready.then(function () { fitAll(); refreshSoon(); });

  /* ------------------------------------------------------------------------
     Magnetic controls lean toward the pointer.
     ------------------------------------------------------------------------ */
  if (fine && !reduce) {
    $$("[data-mag]").forEach(function (el) {
      el.addEventListener("pointermove", function (e) {
        var r = el.getBoundingClientRect();
        el.style.transform = "translate(" + (e.clientX - r.left - r.width / 2) * 0.28 + "px," + (e.clientY - r.top - r.height / 2) * 0.28 + "px)";
      });
      el.addEventListener("pointerleave", function () { el.style.transform = ""; });
    });
  }

  /* rosettes only spin while they are on screen */
  if ("IntersectionObserver" in window) {
    var roseIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { en.target.classList.toggle("is-off", !en.isIntersecting); });
    });
    $$(".rose").forEach(function (r) { roseIO.observe(r); });
  }

  var checksRoot = $(".checks");
  /* live, the pictures are crossfaded by the scroll itself (see checks()), so the
     class is only the resting state for a page with no engine */
  var checksScrubbed = false;
  function checksSelect(i) {
    $$("[data-check]").forEach(function (c, j) { var on = i === j; c.classList.toggle("is-on", on); c.setAttribute("aria-selected", on ? "true" : "false"); });
    $$("[data-check-img]").forEach(function (m, j) {
      var on = i === j;
      if (!checksScrubbed) m.classList.toggle("is-on", on);
      var v = $("video", m);
      if (v) { if (on) tryPlay(v); else v.pause(); }
    });
  }

  /* ------------------------------------------------------------------------
     Static mode (no GSAP, or reduced motion): the finished page.
     ------------------------------------------------------------------------ */
  if (!live) {
    var pre = $("[data-pre]");
    if (pre) pre.remove();
    $$("[data-check]").forEach(function (c, i) { c.addEventListener("click", function () { checksSelect(i); }); });
    measure();
    window.addEventListener("load", measure);
    window.__sahayaReady = true;
    return;
  }

  /* ==========================================================================
     LIVE MODE — everything below needs GSAP.
     ========================================================================== */

  /* ------------------------------------------------------------------------
     Smooth scroll. This is the third ingredient of the reference site's
     "lean" — momentum makes the letter hinge and the emblem overshoot and
     settle. It is also the one people either love or call lag, so it is a
     switch in the menu and the choice is remembered.
     ------------------------------------------------------------------------ */
  var lenis = null;
  function lenisRaf(t) { if (lenis) lenis.raf(t * 1000); }
  function smoothOn() {
    if (lenis || reduce || !window.Lenis) return;
    lenis = new window.Lenis({
      /* 1.2 is the reference site's figure and it kept the page gliding for
         1173ms after the last wheel notch — measured, and it is what "laggy"
         turned out to mean here. 0.6 settles in about half that and still
         carries the momentum the letter hinge and the emblem react to. */
      duration: 0.6,
      easing: function (t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); }
    });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(lenisRaf);
    gsap.ticker.lagSmoothing(0);
    html.classList.add("is-smooth");
  }
  function smoothOff() {
    if (!lenis) return;
    gsap.ticker.remove(lenisRaf);
    gsap.ticker.lagSmoothing(500, 33);
    lenis.destroy();
    lenis = null;
    html.classList.remove("is-smooth");
  }
  /* one place that knows how to move the page, whichever mode is on */
  function scrollToY(y) {
    if (lenis) lenis.scrollTo(y, { immediate: true });
    else window.scrollTo({ top: y, behavior: "instant" });
  }
  function smoothPause(on) { if (lenis) { if (on) lenis.stop(); else lenis.start(); } }
  /* Lighter motion: the continuous effects (the leaning photographs, the moving
     marquees, the turning emblem, the cycling line in the hero) stop. Every
     structural animation, reveal and stage stays exactly as it is. */
  var LITE_KEY = "sahaya.lite";
  var lite = false, liteFns = [], liteChoice = null;
  try { liteChoice = localStorage.getItem(LITE_KEY); } catch (e) {}
  function setLite(on) {
    if (on === lite) return;
    lite = on;
    html.classList.toggle("is-lite", lite);
    $$("[data-lite]").forEach(function (o) { o.setAttribute("aria-pressed", lite ? "true" : "false"); });
    liteFns.forEach(function (f) { f(lite); });
  }
  setLite(liteChoice === "on");
  $$("[data-lite]").forEach(function (b) {
    b.setAttribute("aria-pressed", lite ? "true" : "false");
    b.addEventListener("click", function () {
      setLite(!lite);
      liteChoice = lite ? "on" : "off";               /* a stated choice always wins */
      try { localStorage.setItem(LITE_KEY, liteChoice); } catch (e) {}
    });
  });

  /* If this machine cannot hold its own refresh rate, the page takes the
     continuous effects off by itself. Every reveal, stage and scroll effect
     stays; only what runs every frame stops. A reader who has used the switch
     is never overridden, and the switch shows what is actually on. */
  function watchFrames() {
    if (liteChoice === "on" || liteChoice === "off" || reduce) return;
    var seen = 0, late = 0, budget = 0, prev = 0;
    gsap.ticker.add(function watch(time) {
      var now = time * 1000, d = now - prev;
      prev = now;
      if (!d || d > 400) return;                       /* first frame, or a tab that slept */
      if (!budget) { budget = d; return; }             /* the display's own frame time */
      budget = Math.min(budget, d);
      /* only frames where the page actually moved: an idle page is on time on
         any machine, and stutter only matters while the reader is scrolling */
      if (Math.abs(vel.px) < 0.5) return;
      seen++;
      if (d > budget * 1.7) late++;
      if (seen < 240) return;
      var ratio = late / seen;
      seen = late = 0;                                 /* sample again: a machine can get slower */
      if (ratio <= 0.12) return;
      gsap.ticker.remove(watch);
      /* Switching is a class on <html>, which restyles the whole document.
         Doing that under the reader's hand costs more than it saves, so it
         waits for the page to be still and then for an idle moment. */
      var still = 0;
      gsap.ticker.add(function settle() {
        still = Math.abs(vel.px) < 0.5 ? still + 1 : 0;
        if (still < 30) return;
        gsap.ticker.remove(settle);
        (window.requestIdleCallback || function (f) { setTimeout(f, 1); })(function () { setLite(true); }, { timeout: 1200 });
      });
    });
  }

  var SMOOTH_KEY = "sahaya.smooth";
  /* off unless asked for. The page renders at a flat 60fps either way; what
     momentum costs is the coupling between the hand and the page, and that is
     the thing that reads as lag. */
  function smoothWanted() {
    try { return localStorage.getItem(SMOOTH_KEY) === "on"; } catch (e) { return false; }
  }
  $$("[data-smooth]").forEach(function (b) {
    b.addEventListener("click", function () {
      var next = !lenis;
      if (next) smoothOn(); else smoothOff();
      try { localStorage.setItem(SMOOTH_KEY, next ? "on" : "off"); } catch (e) {}
      $$("[data-smooth]").forEach(function (o) { o.setAttribute("aria-pressed", next ? "true" : "false"); });
      ScrollTrigger.refresh();
    });
    b.setAttribute("aria-pressed", smoothWanted() ? "true" : "false");
  });

  /* ---------- split text: three grammars ----------
     headings  letters tip up on a hinge at their base and slide in (ERA's "slant"),
               and tip away again if you scroll back above them
     script    whole words fade up (a joined face is never split into letters)
     body      lines rise out of a mask, no fade                                   */
  function splitReveal(el, opts) {
    opts = opts || {};
    if (!hasSplit) { gsap.set(el, { visibility: "visible" }); return; }
    var scriptFace = el.classList.contains("scr") || el.getAttribute("data-split") === "words";
    var heading = !scriptFace && !!el.closest(".d0, .d1, .d2, .d3");
    var cfg = scriptFace ? { type: "words", wordsClass: "sw" }
      : heading ? { type: "words,lines", linesClass: "tl", wordsClass: "tw", autoSplit: true }
        : { type: "lines", mask: "lines", linesClass: "sl", autoSplit: true };
    cfg.onSplit = function (self) {
      gsap.set(el, { visibility: "visible" });
      var targets, from, to;
      if (scriptFace) {
        targets = self.words; from = { yPercent: 40, opacity: 0 };
        to = { yPercent: 0, opacity: 1, duration: 1.2, ease: "power4.out", stagger: .08 };
      } else if (heading) {
        /* willChange for the length of the reveal only: without it Chrome
           re-rasterises every giant character each frame, which is the stutter
           the founder saw on the hero; left on permanently it costs memory. */
        /* by word, not by letter. A 3D transform inside a perspective gives every
           target its own compositor layer for as long as it holds the transform:
           per letter that was 233 live layers across the page, and scrolling
           dragged. Per word the hinge looks the same and costs a quarter. */
        targets = self.words;
        from = { rotationX: 86, x: "0.25em", opacity: 0, transformOrigin: "50% 100%", willChange: "transform, opacity" };
        /* no force3D: true here. It pins translateZ(0) permanently, which gives
           every character its own compositor layer — 367 layers and ~500MB of
           GPU memory across the page, which is what made scrolling drag.
           GSAP's default ("auto") uses the 3D transform only while tweening. */
        /* the end state is the identity transform, so dropping it changes nothing
           on screen — and a word holding any 3D transform holds a layer */
        var drop = function () {
          gsap.set(this.targets(), { clearProps: "transform,willChange" });
          el.classList.remove("is-hinge");
        };
        to = {
          rotationX: 0, x: 0, opacity: 1, duration: 1.05, ease: "power3.out", stagger: .055,
          onStart: function () { el.classList.add("is-hinge"); },
          onComplete: drop, onReverseComplete: drop
        };
      } else {
        targets = self.lines; from = { yPercent: 112 };
        to = { yPercent: 0, duration: 1.05, ease: "power4.out", stagger: .085 };
      }
      if (opts.paused) {
        to.paused = true;
        var a = gsap.fromTo(targets, from, to);
        /* autoSplit re-runs this on a resize or a font swap. The first one is
           handed out to be played with the hero; any later one belongs to text
           the reader has already seen, so it goes straight to its end state
           rather than sitting invisible forever. */
        if (opts.played && opts.played()) a.progress(1);
        else opts.paused(a);
        return a;
      }
      to.scrollTrigger = heading
        ? { trigger: el, start: "top 92%", toggleActions: "play none none reverse" }
        : { trigger: el, start: "top 92%", once: true };
      return gsap.fromTo(targets, from, to);
    };
    SplitText.create(el, cfg);
  }

  /* ---------- image reveals: wipe bottom-to-top once the picture has decoded ---------- */
  function revealImages() {
    $$("[data-reveal-img]").forEach(function (w) {
      var m = w.querySelector("img, video");
      var tl = gsap.timeline({ paused: true });
      tl.to(w, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.4, ease: "power3.inOut" }, 0);
      if (m) tl.to(m, { scale: 1, duration: 2, ease: "power3.out" }, 0);
      ScrollTrigger.create({ trigger: w, start: "top 90%", once: true, onEnter: function () { mediaReady(m).then(function () { tl.play(); }); } });
    });
    $$("[data-line]").forEach(function (l) {
      gsap.fromTo(l, { scaleX: 0 }, { scaleX: 1, duration: 1.2, ease: "power3.inOut", scrollTrigger: { trigger: l, start: "top 94%", once: true } });
    });
    $$("[data-par]").forEach(function (el) {
      var p = parseFloat(el.getAttribute("data-par")) || 8;
      gsap.fromTo(el, { yPercent: p }, { yPercent: -p, ease: "none", scrollTrigger: { trigger: el, start: "top bottom", end: "bottom top", scrub: true } });
    });
  }

  /* ---------- rosettes: over-long windows, so they are always mid-travel ---------- */
  function rosettes() {
    $$("[data-rose]").forEach(function (r) {
      var d = parseFloat(r.getAttribute("data-rose")) || 10;
      gsap.fromTo(r, { yPercent: 0 }, { yPercent: d * 3, ease: "none", scrollTrigger: { trigger: r.parentElement, start: "top 125%", end: "bottom -25%", scrub: true } });
    });
  }

  /* ---------- the emblem spins with the reader: faster as they scroll, and the way they scroll ---------- */
  /* One reading of the scroll's speed per frame, shared by everything that
     reacts to it — the emblem, the marquees and the leaning pictures. Three
     separate tickers each read scrollY and each forced a layout. */
  var velOn = false;
  /* On a 144Hz screen the frame budget is 6.9ms, not 16.7ms. The decorative
     writers — the turning emblem, the leaning photographs, the marquee speed —
     are imperceptible at half rate, so above 90Hz they run every other frame
     and hand the difference back to the scroll. */
  var halfRate = false, tick2 = 0;
  /* Measured on a quiet page, and again if the window moves to another screen.
     Probing during boot read the compile and first paint as a slow display. */
  function measureRefresh() {
    var n = 0, t0 = 0;
    requestAnimationFrame(function () {
      t0 = performance.now();
      (function s() {
        if (++n < 24) return requestAnimationFrame(s);
        halfRate = (1000 / ((performance.now() - t0) / n)) > 90;
      })();
    });
  }
  setTimeout(measureRefresh, 3000);
  onResize(function () { setTimeout(measureRefresh, 400); });
  function everyOther() { return halfRate && (tick2 & 1); }
  function velocity() {
    if (velOn) return;
    velOn = true;
    velPrev = window.scrollY;
    /* no read of its own. frame() already reads the scroll position once a
       frame and hands it here; a second read costs a forced layout, and the
       profile put 4.5% of a throttled scroll in this one line. */
    gsap.ticker.add(function () {
      tick2++;
      vel.eased += (Math.min(Math.abs(vel.px), 120) - vel.eased) * 0.1;
      vel.px *= 0.86;   /* decays on its own when no scroll event arrives */
    }, false, true);
  }

  function emblem() {
    var ring = $("[data-ring]");
    if (!ring) return;
    velocity();
    var angle = 0;
    var carried = 0;
    gsap.ticker.add(function (time, dt) {
      if (lite) return;
      /* the skipped frame's time is carried, not lost, or the emblem turns at
         half speed on a 144Hz screen */
      carried += dt;
      if (everyOther()) return;
      angle = (angle + vel.dir * (9 + vel.eased * 7) * (carried / 1000)) % 360;
      carried = 0;
      ring.style.transform = "rotate(" + angle.toFixed(2) + "deg)";
    });
  }

  /* ---------- big scroll-driven boxes get their own layer while in view ----------
     Measured neutral on integrated graphics and a clear win on a discrete GPU,
     so it stays — but only for the section the reader is actually looking at. */
  function promote() {
    var SEL = ["[data-hero-bg]", "[data-hero-copy]", "[data-quote-bg]", "[data-corpus-bg]",
               "[data-arch-bg]", "[data-checks-zoom]", "[data-win-wall]", ".hs_track", ".marq_track"];
    $$(SEL.join(",")).forEach(function (el) {
      var sec = el.closest("section, .marq") || el;
      ScrollTrigger.create({
        trigger: sec, start: "top bottom+=40%", end: "bottom top-=40%",
        onToggle: function (s) { el.style.willChange = s.isActive ? "transform" : ""; }
      });
    });
  }

  /* ---------- marquees answer the scroll: direction follows it, speed rides it ---------- */
  function marquees() {
    var bands = $$(".marq");
    if (!bands.length) return;
    var loops = bands.map(function (b) {
      var track = $(".marq_track", b);
      b.classList.add("is-js");
      var base = b.classList.contains("marq--rev") ? -1 : 1;
      var tw = gsap.to(track, { xPercent: -50, duration: 44, ease: "none", repeat: -1 });
      tw.timeScale(base);
      /* a strip off the screen still wrote a transform every frame and held its
         layer: four of them ran the whole time the page was open */
      if ("IntersectionObserver" in window) {
        tw.pause();
        var onScreen = false;
        new IntersectionObserver(function (es) {
          es.forEach(function (e) { onScreen = e.isIntersecting; });
          if (onScreen && !lite) tw.play(); else tw.pause();
        }, { rootMargin: "20% 0px" }).observe(b);
        /* and react the moment the switch is thrown, not at the next crossing */
        liteFns.push(function (on) { if (on || !onScreen) tw.pause(); else tw.play(); });
      }
      return { tw: tw, base: base, el: b };
    });
    velocity();
    var want = 1, now = 1, written = 0;
    gsap.ticker.add(function () {
      if (everyOther()) return;
      /* direction of travel flips with the reader; speed rides the velocity */
      if (Math.abs(vel.px) > 0.6) want = vel.dir;
      var boost = Math.min(5, 1 + vel.eased / 16);
      now += (want * boost - now) * 0.08;
      if (Math.abs(now - written) < 0.01) return;   /* a timeScale write is not free */
      written = now;
      for (var i = 0; i < loops.length; i++) {
        if (loops[i].tw.paused()) continue;
        loops[i].tw.timeScale(loops[i].base * now);
      }
    });
  }

  /* ---------- photographs lean with the speed of the scroll and settle ---------- */
  function lean() {
    if (reduce) return;
    var live_ = [];
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        var i = live_.indexOf(e.target);
        if (e.isIntersecting && i < 0) {
          live_.push(e.target);
          /* a rotating picture without a layer is re-rasterised on every frame;
             it gets one while it is on screen and gives it back on the way out */
          e.target.style.willChange = "transform";
        } else if (!e.isIntersecting && i >= 0) {
          live_.splice(i, 1);
          e.target.style.willChange = "";
          gsap.set(e.target, { rotation: 0, scale: 1 });   /* never left mid-lean */
        }
      });
    }, { rootMargin: "10% 0px" });
    var set = new WeakMap();
    $$("[data-lean]").forEach(function (m) {
      io.observe(m);
      /* a prepared setter: gsap.set re-parses its arguments on every call, and
         this runs for every visible picture on every frame */
      set.set(m, gsap.quickSetter(m, "css"));
    });
    velocity();
    var cur = 0;
    gsap.ticker.add(function () {
      if (lite || everyOther()) return;
      var want = clamp(vel.px / 22, -1.5, 1.5);   /* degrees, signed by direction */
      cur += (want - cur) * 0.12;
      if (Math.abs(cur) < 0.004 && Math.abs(want) < 0.004) return;
      var deg = Math.round(cur * 1000) / 1000;
      /* the scale keeps the rotated picture covering its own frame */
      var css = { rotation: deg, scale: 1 + Math.abs(deg) * 0.02 };
      for (var i = 0; i < live_.length; i++) {
        var s = set.get(live_[i]);
        if (s) s(css); else gsap.set(live_[i], css);
      }
    });
  }

  /* ---------- the four steps are threaded by a line that draws as you read ---------- */
  function route() {
    var steps = $(".steps");
    if (!steps) return;
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "how_route");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("preserveAspectRatio", "none");
    var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1");
    path.setAttribute("vector-effect", "non-scaling-stroke");
    svg.appendChild(path);
    steps.appendChild(svg);

    function shape() {
      var box = steps.getBoundingClientRect();
      svg.setAttribute("viewBox", "0 0 " + Math.round(box.width) + " " + Math.round(box.height));
      /* anchored in the empty gutter between the picture and the copy, at the
         height of each numeral — a line through a heading is a line in the way */
      var pts = $$(".step", steps).map(function (st) {
        var m = $(".step_media", st).getBoundingClientRect();
        var cp = $(".step_copy", st).getBoundingClientRect();
        var num = $(".step_n", st).getBoundingClientRect();
        var gap = m.left < cp.left ? (m.right + cp.left) / 2 : (cp.right + m.left) / 2;
        return { x: gap - box.left, y: num.top - box.top + num.height / 2 };
      });
      if (pts.length < 2) return;
      var d = "M" + pts[0].x.toFixed(1) + " " + pts[0].y.toFixed(1);
      for (var i = 1; i < pts.length; i++) {
        var a = pts[i - 1], b = pts[i], my = (a.y + b.y) / 2;
        /* an S through the mid-height keeps the line off the copy on both sides */
        d += " C" + a.x.toFixed(1) + " " + my.toFixed(1) + " " + b.x.toFixed(1) + " " + my.toFixed(1) +
             " " + b.x.toFixed(1) + " " + b.y.toFixed(1);
      }
      path.setAttribute("d", d);
    }
    shape();
    /* Revealed by moving a mask, not by animating a dash offset: a dash offset
       repaints the whole path on the main thread on every frame of the scrub,
       which measured as a dozen late frames at 144Hz. A transform composites. */
    var ns = "http://www.w3.org/2000/svg";
    var defs = document.createElementNS(ns, "defs");
    var mask = document.createElementNS(ns, "mask");
    mask.setAttribute("id", "route-mask");
    mask.setAttribute("maskUnits", "userSpaceOnUse");
    var wipe = document.createElementNS(ns, "rect");
    wipe.setAttribute("fill", "#fff");
    wipe.setAttribute("x", "0");
    wipe.setAttribute("y", "0");
    mask.appendChild(wipe);
    defs.appendChild(mask);
    svg.insertBefore(defs, path);
    path.setAttribute("mask", "url(#route-mask)");

    function fit() {
      var box = steps.getBoundingClientRect();
      wipe.setAttribute("width", Math.ceil(box.width));
      wipe.setAttribute("height", Math.ceil(box.height));
      gsap.set(wipe, { transformOrigin: "50% 0%" });
    }
    fit();
    gsap.fromTo(wipe, { scaleY: 0 }, {
      scaleY: 1, ease: "none", transformOrigin: "50% 0%",
      scrollTrigger: {
        trigger: steps, start: "top 72%", end: "bottom 78%", scrub: true,
        invalidateOnRefresh: true, onRefresh: function () { shape(); fit(); }
      }
    });
  }

  /* ---------- 0 · hero: the copy leaves at twice the photograph's speed, then the photograph zooms ---------- */
  var heroIntro = null, heroDone = null;
  function hero() {
    var sec = $(".hero");
    if (!sec) return;
    var bg = $("[data-hero-bg]"), copy = $("[data-hero-copy]"), scrim = $("[data-hero-scrim]");
    var tl = gsap.timeline({ scrollTrigger: { trigger: sec, start: "top top", end: "bottom bottom", scrub: true, invalidateOnRefresh: true } });
    tl.to(copy, { y: function () { return -vh() * 0.74; }, ease: "power1.inOut", duration: 0.6 }, 0)
      .to(bg, { y: function () { return -vh() * 0.37; }, ease: "power1.inOut", duration: 0.6 }, 0)
      /* a phone shows the narrow crop of a 1672px photograph; it is kept to a softer zoom there */
      .to(bg, { scale: function () { return vw() <= 700 ? 1.45 : 1.8; }, ease: "power2.in", duration: 0.6 }, 0.4)
      .to(scrim, { opacity: 0.35, ease: "none", duration: 0.4 }, 0.6);

    var arc = $("[data-arc]");
    var pic = $(".hero_bg img");
    var parts = [];
    var heroPlayed = false;
    $$("[data-split]", sec).forEach(function (el) {
      splitReveal(el, { paused: function (a) { parts.push(a); }, played: function () { return heroPlayed; } });
    });
    heroIntro = function () {
      /* A full-screen photograph scaling without a layer is a full re-raster
         every frame — at 144Hz that is a 6.9ms budget spent on one element.
         promote() runs with the deferred build, far too late for this. */
      if (pic) {
        pic.style.willChange = "transform";
        gsap.fromTo(pic, { scale: 1.18 }, { scale: 1, duration: 1.6, ease: "power3.out",
          onComplete: function () { pic.style.willChange = ""; } });
      }
      /* the arc fades rather than draws: animating strokeDasharray repaints the
         whole circle on the main thread on every frame */
      gsap.fromTo(arc, { opacity: 0 }, { opacity: 1, duration: 1.4, ease: "power2.out", delay: .3 });
      heroPlayed = true;
      var longest = 0;
      parts.forEach(function (a, i) {
        var d = 0.1 + i * 0.1;
        longest = Math.max(longest, d + a.duration());
        a.delay(d).play();
      });
      gsap.delayedCall(longest, function () { if (heroDone) heroDone(); });
    };
  }

  /* ---------- arches open as they arrive; the statement's words pull apart ---------- */
  function arches() {
    $$("[data-arch-bg]").forEach(function (bg) {
      gsap.fromTo(bg, { scaleX: 0.72 }, { scaleX: 1, ease: "none", scrollTrigger: { trigger: bg.closest(".arch"), start: "top bottom", end: "top 25%", scrub: true } });
    });
    var spread = $("[data-spread]");
    if (!spread) return;
    var lines = $$(".spread_l", spread);
    lines.forEach(function (l) {
      var gaps = Math.max(1, l.textContent.trim().split(/\s+/).length - 1);
      gsap.fromTo(l, { wordSpacing: "0px" }, {
        wordSpacing: function () {
          var fs = parseFloat(getComputedStyle(l).fontSize);
          gsap.set(l, { wordSpacing: 0 });
          var room = (spread.clientWidth - l.scrollWidth) / gaps;
          return Math.max(0, Math.min(fs * 1.5, room * 0.96)) + "px";
        },
        ease: "none",
        scrollTrigger: { trigger: spread.closest(".arch"), start: "top bottom", end: "bottom top", scrub: true, invalidateOnRefresh: true }
      });
    });
    gsap.fromTo(lines, { yPercent: 60, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 1.2, ease: "power4.out", stagger: .12, scrollTrigger: { trigger: spread, start: "top 90%", once: true } });
  }

  /* ---------- 2 · the giant title's two lines drift apart, each inside its own margin ---------- */
  function problem() {
    if (!giant || giantLines.length < 2) return;
    ScrollTrigger.addEventListener("refreshInit", fitGiant);
    var gutPx = function () { return clamp(vw() * 0.034, 20, 48); };
    var room1 = function () { return Math.max(0, parseFloat(getComputedStyle(giant).paddingLeft) - gutPx()); };
    var room2 = function () { return Math.min(parseFloat(getComputedStyle(giantLines[1]).paddingLeft) || 0, vw() * 0.1); };
    /* the drift finishes as the title nears the top, so the first letter is back in its lane
       (clear of the roundel) by the time it gets there */
    var st = { trigger: giant, start: "top bottom", end: "top 12%", scrub: true, invalidateOnRefresh: true };
    gsap.fromTo(giantLines[0], { x: function () { return -room1(); } }, { x: 0, ease: "none", scrollTrigger: st });
    gsap.fromTo(giantLines[1], { x: 0 }, { x: function () { return -room2(); }, ease: "none", scrollTrigger: Object.assign({}, st) });
    gsap.fromTo(giantLines, { yPercent: 50, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 1.3, ease: "power4.out", stagger: .12, scrollTrigger: { trigger: giant, start: "top 90%", once: true } });
    var first = $(".slide.is-active .slide_img");
    if (first) {
      var tl = gsap.timeline({ paused: true }).fromTo(first, { clipPath: "inset(100% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.4, ease: "power3.inOut" });
      ScrollTrigger.create({ trigger: first, start: "top 90%", once: true, onEnter: function () { mediaReady($("img", first)).then(function () { tl.play(); }); } });
    }
  }

  /* ---------- 3 · quote: parallax that runs only while the section leaves ---------- */
  function quote() {
    gsap.fromTo("[data-quote-bg]", { yPercent: 0 }, { yPercent: 20, ease: "none", scrollTrigger: { trigger: ".quote", start: "bottom bottom", end: "bottom top", scrub: true } });
  }

  /* ---------- 4 · how it works: the head grows into place ---------- */
  function how() {
    var head = $("[data-grow]");
    if (!head) return;
    gsap.fromTo(head, { opacity: 0.3, scale: 0.94 }, { opacity: 1, scale: 1, ease: "none", scrollTrigger: { trigger: head, start: "top bottom", end: "top 40%", scrub: true } });
  }

  /* ---------- 5 · the sideways stage (561px and up; below that it stacks) ---------- */
  function sideways(mm) {
    if (!$(".hs")) return;
    mm.add("(min-width: 561px)", function () {
      var sec = $(".hs"), track = $("[data-hs-track]");
      sec.classList.add("is-live");
      var hold = function () { return vh() * 0.25; };
      var dist = function () { return Math.max(0, track.scrollWidth - vw()); };
      var size = function () { sec.style.height = (dist() + hold() * 2 + vh()) + "px"; };
      size();
      ScrollTrigger.addEventListener("refreshInit", size);
      var travel = gsap.to(track, {
        x: function () { return -dist(); }, ease: "none",
        scrollTrigger: { trigger: sec, start: function () { return "top top-=" + hold(); }, end: function () { return "+=" + dist(); }, scrub: true, invalidateOnRefresh: true }
      });
      gsap.fromTo("[data-hs-prog]", { scaleX: 0 }, { scaleX: 1, ease: "none", scrollTrigger: { trigger: sec, start: "top top", end: "bottom bottom", scrub: true } });
      $$("[data-hs-line]").forEach(function (l) {
        gsap.fromTo(l, { xPercent: 0 }, { xPercent: parseFloat(l.getAttribute("data-hs-line")) * 22, ease: "none", scrollTrigger: { trigger: sec, start: "top top", end: "bottom bottom", scrub: true } });
      });
      $$("[data-frame]").forEach(function (f) {
        var w = $(".frame_img", f), m = $("img, video", w), cap = f.querySelectorAll("figcaption > *");
        gsap.set(w, { clipPath: "inset(100% 0% 0% 0%)" });
        if (m) gsap.set(m, { scale: 1.4 });
        gsap.set(cap, { yPercent: 60, opacity: 0 });
        var tl = gsap.timeline({ paused: true });
        tl.to(w, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.3, ease: "power3.inOut" }, 0);
        if (m) tl.to(m, { scale: 1, duration: 1.8, ease: "power3.out" }, 0);
        tl.to(cap, { yPercent: 0, opacity: 1, duration: .9, ease: "power3.out", stagger: .07 }, .35);
        ScrollTrigger.create({ trigger: f, containerAnimation: travel, start: "left 92%", once: true, onEnter: function () { mediaReady(m).then(function () { tl.play(); }); } });
      });
      return function () {
        ScrollTrigger.removeEventListener("refreshInit", size);
        sec.classList.remove("is-live");
        sec.style.height = "";
        gsap.set(track, { clearProps: "transform" });
        $$("[data-frame]").forEach(function (f) { gsap.set([$(".frame_img", f), $(".frame_img img, .frame_img video", f)].concat($$("figcaption > *", f)), { clearProps: "all" }); });
      };
    });
  }

  /* ---------- 6 · a plate at two speeds ---------- */
  function plate() {
    gsap.fromTo("[data-plate-bg]", { yPercent: -4 }, { yPercent: 8, ease: "none", scrollTrigger: { trigger: ".plate", start: "top bottom", end: "bottom top", scrub: true } });
    gsap.fromTo("[data-plate-img]", { scale: 1 }, { scale: 1.15, ease: "none", scrollTrigger: { trigger: ".plate", start: "top bottom", end: "bottom bottom", scrub: true } });
  }

  /* ---------- 7 · the result: bars draw in, pins pop ---------- */
  function result() {
    $$(".row_bar").forEach(function (b) {
      gsap.fromTo(b, { scaleX: 0 }, { scaleX: function () { return parseFloat(b.style.getPropertyValue("--w")) || 1; }, duration: 1.2, ease: "power3.out", scrollTrigger: { trigger: ".rows", start: "top 85%", once: true } });
    });
    gsap.fromTo(".pin", { scale: 0 }, { scale: 1, duration: .8, ease: "back.out(2)", stagger: .12, clearProps: "transform", scrollTrigger: { trigger: ".pins", start: "top 85%", once: true } });
  }

  /* ---------- 9 · the checks stage: scroll walks the list, then the stage zooms and dissolves ---------- */
  function checks(mm) {
    if (!checksRoot) return;
    var items = $$("[data-check]");
    var n = items.length;
    var span = 0.8; /* the first 80% of the stage walks the list; the last 20% zooms out */
    mm.add("(min-width: 561px)", function () {
      checksRoot.classList.add("is-live");
      var idx = -1;
      var st = ScrollTrigger.create({
        trigger: checksRoot, start: "top top", end: "bottom bottom",
        onUpdate: function (s) {
          var i = Math.min(n - 1, Math.floor((s.progress / span) * n));
          if (i !== idx) { idx = i; checksSelect(i); }
        }
      });
      var tl = gsap.timeline({ scrollTrigger: { trigger: checksRoot, start: "top top", end: "bottom bottom", scrub: true } });
      tl.to({}, { duration: span })
        .to("[data-checks-zoom]", { scale: 1.6, ease: "power2.in", duration: 1 - span }, span)
        .to("[data-checks-fade]", { opacity: 0, ease: "power2.in", duration: 1 - span }, span);

      /* the pictures crossfade with the scroll rather than snapping at a
         threshold: each change is spread over half the distance it owns */
      var shots = $$("[data-check-img]");
      checksScrubbed = true;
      shots.forEach(function (m) { m.classList.remove("is-on"); });
      gsap.set(shots[0], { opacity: 1, scale: 1 });
      gsap.set(shots.slice(1), { opacity: 0, scale: 1.07 });
      var slice = span / n, d = slice * 0.55;
      for (var k = 1; k < shots.length; k++) {
        var at = k * slice - d / 2;
        tl.to(shots[k - 1], { opacity: 0, ease: "none", duration: d }, at)
          .to(shots[k], { opacity: 1, scale: 1, ease: "none", duration: d }, at);
      }
      var handlers = items.map(function (c, i) {
        var h = function () { scrollToY(st.start + ((i + 0.5) / n) * span * (st.end - st.start)); };
        c.addEventListener("click", h);
        return h;
      });
      return function () {
        checksRoot.classList.remove("is-live");
        checksScrubbed = false;
        items.forEach(function (c, i) { c.removeEventListener("click", handlers[i]); });
        gsap.set(["[data-checks-zoom]", "[data-checks-fade]", "[data-check-img]"], { clearProps: "all" });
        checksSelect(0);
      };
    });
    mm.add("(max-width: 560px)", function () {
      var handlers = items.map(function (c, i) { var h = function () { checksSelect(i); }; c.addEventListener("click", h); return h; });
      return function () { items.forEach(function (c, i) { c.removeEventListener("click", handlers[i]); }); };
    });
  }

  /* ---------- 10 · the corpus: a visible photograph, numbers that count once ---------- */
  function corpus() {
    gsap.fromTo("[data-corpus-bg]", { yPercent: -6 }, { yPercent: 6, ease: "none", scrollTrigger: { trigger: ".corpus", start: "top bottom", end: "bottom top", scrub: true } });
    $$("[data-count]").forEach(function (el) {
      var to = parseInt(el.getAttribute("data-count"), 10), o = { v: 0 };
      el.textContent = "0";
      gsap.to(o, { v: to, duration: 1.8, ease: "power3.out", scrollTrigger: { trigger: el, start: "top 88%", once: true }, onUpdate: function () { el.textContent = String(Math.round(o.v)); } });
    });
  }

  /* ---------- 11 · the window: four wall bars part to open an aperture, then the wall blows past ----------
     Bars move by transform only, so the whole stage is composited — the earlier
     clip-path version repainted two full-screen layers on every frame. */
  function windowStage(mm) {
    if (!$(".win")) return;
    mm.add("(min-width: 561px)", function () {
      var sec = $(".win"), wall = $("[data-win-wall]");
      sec.classList.add("is-live");
      var img = $("[data-win-view] > img");
      var T = $("[data-bar='t']"), B = $("[data-bar='b']"), L = $("[data-bar='l']"), R = $("[data-bar='r']");
      var tl = gsap.timeline({ scrollTrigger: { trigger: sec, start: "top top", end: "bottom bottom", scrub: true } });
      /* each bar is a full-screen panel; its inner edge is the window's edge (in % of the screen) */
      tl.fromTo(T, { yPercent: -66 }, { yPercent: -84, ease: "none", duration: 0.5 }, 0)
        .fromTo(B, { yPercent: 66 }, { yPercent: 84, ease: "none", duration: 0.5 }, 0)
        .fromTo(L, { xPercent: -58 }, { xPercent: -88, ease: "none", duration: 0.5 }, 0)
        .fromTo(R, { xPercent: 58 }, { xPercent: 88, ease: "none", duration: 0.5 }, 0)
        .to(L, { xPercent: -100, ease: "none", duration: 0.1 }, 0.5)
        .to(R, { xPercent: 100, ease: "none", duration: 0.1 }, 0.5)
        .to(wall, { scale: 1.84, ease: "power2.inOut", duration: 0.4 }, 0.6)
        /* the rosettes flank the closed window and leave sideways as it opens, never crossing the view */
        .to("[data-win-rose='-1']", { xPercent: -70, opacity: 0, ease: "power1.in", duration: 0.28 }, 0.1)
        .to("[data-win-rose='1']", { xPercent: 70, opacity: 0, ease: "power1.in", duration: 0.28 }, 0.1)
        .to(".win_look", { opacity: 0, ease: "none", duration: 0.12 }, 0.08)
        .fromTo(img, { scale: 1.22 }, { scale: 1, ease: "none", duration: 1 }, 0)
        .fromTo("[data-win-copy] > *", { y: 40, opacity: 0 }, { y: 0, opacity: 1, ease: "power2.out", duration: 0.22, stagger: 0.04 }, 0.66);
      return function () { sec.classList.remove("is-live"); gsap.set([wall, img, T, B, L, R, "[data-win-copy] > *", ".win_rose", ".win_look"], { clearProps: "all" }); };
    });
  }

  /* ---------- 13 · start: the plate drifts ---------- */
  function start() {
    gsap.fromTo("[data-start-bg]", { yPercent: -8 }, { yPercent: 8, ease: "none", scrollTrigger: { trigger: ".start", start: "top bottom", end: "bottom bottom", scrub: true } });
  }

  /* ---------- 14 · footer: the squeeze, locked to the scroll, on the photograph only ----------
     The frame narrows by scale and the picture inside is counter-scaled by the exact
     inverse, so it reads as a window closing in — at compositor cost, not a repaint. */
  function footer() {
    var frameEl = $("[data-foot-media]"), picEl = $("[data-foot-img]");
    if (!frameEl || !picEl) return;
    var sq = { p: 0 };
    function apply() {
      var narrow = vw() < 761;
      var sx = 1 - sq.p * (narrow ? 0.16 : 0.48), sy = 1 - sq.p * (narrow ? 0.10 : 0.14);
      frameEl.style.transform = "scale(" + sx + "," + sy + ")";
      picEl.style.transform = "scale(" + (1 / sx) + "," + (1 / sy) + ")";
    }
    gsap.to(sq, { p: 1, ease: "none", onUpdate: apply, scrollTrigger: { trigger: ".foot", start: "top 60%", end: "bottom bottom", scrub: true } });
    gsap.fromTo("[data-foot-in]", { opacity: 0.25, y: 60 }, { opacity: 1, y: 0, ease: "none", scrollTrigger: { trigger: ".foot", start: "top 80%", end: "top 20%", scrub: true } });
  }

  /* ---------- preloader ----------
     The rosette draws itself while the count runs, then two arch-edged panels lift
     off. The lift is a Web Animation on transform, so it runs on the compositor and
     cannot stall when the main thread is busy; refreshes are held until it is done,
     and it waits for the hero photograph to decode so the reveal lands on a picture. */
  function lockScroll(on) {
    smoothPause(on);
    var stop = function (e) { e.preventDefault(); };
    var keys = function (e) { if (/^(ArrowDown|ArrowUp|PageDown|PageUp|Home|End| )$/.test(e.key)) e.preventDefault(); };
    if (on) {
      lockScroll.h = [stop, keys];
      window.addEventListener("wheel", stop, { passive: false });
      window.addEventListener("touchmove", stop, { passive: false });
      window.addEventListener("keydown", keys);
    } else if (lockScroll.h) {
      window.removeEventListener("wheel", lockScroll.h[0], { passive: false });
      window.removeEventListener("touchmove", lockScroll.h[0], { passive: false });
      window.removeEventListener("keydown", lockScroll.h[1]);
    }
  }
  var curtain = null;
  function curtainStart() {
    var pre = $("[data-pre]");
    if (!pre || window.scrollY > 20 || !pre.animate) { if (pre) pre.remove(); return; }
    curtain = pre;
    curtainUp = true;
    lockScroll(true);
    pre.classList.add("is-drawing");
    var num = $("[data-pre-count]", pre), t0 = performance.now(), span = 700;
    /* about twelve steps, not sixty: a text write is a style and layout pass,
       and the reader cannot read ninety-nine numbers in seven-tenths of a second */
    var beat = setInterval(function () {
      if (!curtain) { clearInterval(beat); return; }
      var p = Math.min(1, (performance.now() - t0) / span);
      var e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      num.textContent = pad(Math.round(e * 99));
      if (p >= 1) clearInterval(beat);
    }, 58);
    curtainStart.counted = wait(span);
  }
  function curtainLift(then) {
    if (!curtain) { if (heroIntro) heroIntro(); then(); return; }
    var pre = curtain;
    Promise.all([curtainStart.counted, mediaReady($(".opening > img, .hero_bg img"), 1200)]).then(function () {
      var io = "cubic-bezier(.77,0,.175,1)";
      $(".pre_in", pre).animate([{ opacity: 1, transform: "translateY(0)" }, { opacity: 0, transform: "translateY(-30px)" }], { duration: 420, easing: "cubic-bezier(.55,0,1,.45)", fill: "forwards" });
      $(".pre_panel--a", pre).animate([{ transform: "translateY(0)" }, { transform: "translateY(-100%)" }], { duration: 950, delay: 100, easing: io, fill: "forwards" });
      var last = $(".pre_panel--b", pre).animate([{ transform: "translateY(0)" }, { transform: "translateY(-100%)" }], { duration: 950, delay: 200, easing: io, fill: "forwards" });
      setTimeout(function () { if (heroIntro) heroIntro(); }, 440);
      /* a hidden tab may never run these animations; the page must not wait on them */
      var give = setTimeout(finish, 4000);
      function finish() {
        if (!curtain) return;
        clearTimeout(give);
        pre.remove();
            curtain = null;
        lockScroll(false);
        curtainUp = false;
        if (refreshPending) { refreshPending = false; refreshSoon(80); }
        /* the rest of the page is built now: splitting every heading and creating a
           hundred triggers is ~100ms of main thread, and during the curtain that was
           the only thing the reader could see stutter */
        (window.requestIdleCallback || function (f) { setTimeout(f, 1); })(then, { timeout: 400 });
      }
      last.finished.then(finish);
    });
  }

  /* Bumped whenever this file changes, and shown in the ?fps overlay: it is the
     only way to tell from a screenshot whether the page being measured is the
     one that was just fixed, or a copy the browser kept. */
  var BUILD = "b21:38";

  /* ---------- ?fps : a live readout, so "it feels slow" can name a place ---------- */
  function fpsMeter() {
    if (!/[?&]fps\b/.test(location.search)) return;
    var el = document.createElement("div");
    el.style.cssText = "position:fixed;left:12px;top:12px;z-index:200;background:#3e362e;color:#ede9cf;" +
      "font:600 12px/1.5 ui-monospace,Consolas,monospace;padding:8px 10px;border-radius:4px;pointer-events:none;white-space:pre";
    document.body.appendChild(el);
    var frames = [], last = performance.now(), worst = 0, dropped = 0;
    /* time while the tab is hidden or the window is not focused is not a frame:
       counting it made a window switch look like a two-second stall */
    var wake = function () { last = performance.now(); };
    document.addEventListener("visibilitychange", wake);
    window.addEventListener("focus", wake);
    window.addEventListener("blur", wake);
    var skipped = 0;
    gsap.ticker.add(function () {
      var now = performance.now(), d = now - last; last = now;
      if (document.hidden || !document.hasFocus()) return;
      /* Chrome stops serving frames to a window that is behind another one, and
         gives no event for it — so the first frame back looks like a stall of
         hundreds of milliseconds. A real rendering stall on this page is tens.
         Anything above a quarter of a second is the window, not the page. */
      if (d > 250) { skipped++; return; }
      frames.push(d);
      if (d > 32) dropped++;
      if (d > worst) worst = d;
      if (frames.length < 30) return;
      var sum = 0; for (var i = 0; i < frames.length; i++) sum += frames[i];
      var fps = Math.round(1000 / (sum / frames.length));
      frames.length = 0;
      var here = "", mark = window.scrollY + innerHeight * 0.4;
      for (var k = 0; k < geo.blocks.length; k++) {      /* cached geometry, no layout */
        if (geo.blocks[k].top <= mark) here = geo.blocks[k].id || here;
      }
      el.textContent = fps + " fps   dropped " + dropped + "   worst " + Math.round(worst) + "ms   " +
        BUILD + (skipped ? "  (" + skipped + " away)" : "") + "   " + here;
    });
  }

  /* ---------- boot ---------- */
  function boot() {
    /* callbacks at the ends of a trigger, not on every update: with ~120
       triggers that is a lot of work for nothing on a slow frame */
    ScrollTrigger.config({ limitCallbacks: true, ignoreMobileResize: true });
    var mm = gsap.matchMedia();
    /* the first screen only: the hero timeline, its (paused) reveals, and the emblem */
    hero();
    emblem();
    fpsMeter();
    window.__sahayaReady = true;
    ScrollTrigger.refresh();
    measure();
    var restDone = false;
    function once(f) { return function () { if (restDone) return; restDone = true; f(); }; }
    var rest = once(function () {
      try { build(); }
      catch (e) {
        /* the page must never be left at visibility:hidden because setup failed */
        if (window.console) console.error("pryce: below-fold build failed", e);
        html.classList.remove("motion");
        html.classList.add("static");
      }
    });
    function build() {
      /* everything below the fold, once the curtain is out of the way — but built in
         slices with a frame budget. Done in one block it was a ~100ms task, long
         enough to drop a frame for a reader who starts scrolling straight away. */
      var steps = [];
      $$("[data-split]").forEach(function (el) {
        if (!el.closest(".hero")) steps.push(function () { splitReveal(el); });
      });
      [revealImages, rosettes, arches, problem, quote, how, marquees, lean, route, promote,
       plate, result, corpus, start, footer,
       /* the three pinned stages are the expensive ones to build, and the
          furthest down the page: they go last so nothing nearer waits on them */
       function () { sideways(mm); }, function () { checks(mm); }, function () { windowStage(mm); }
      ].forEach(function (f) { steps.push(f); });

      /* In genuine idle time, not on every animation frame. Building this is
         ~300 layouts; sliced across rAF it still competed with whatever the
         reader was watching, which on a modest laptop is the hero stuttering. */
      var i = 0;
      var idle = window.requestIdleCallback || function (f) {
        return setTimeout(function () { f({ timeRemaining: function () { return 5; } }); }, 16);
      };
      (function slice(deadline) {
        var t = performance.now();
        var room = function () {
          if (deadline && deadline.timeRemaining) return deadline.timeRemaining() > 2 && performance.now() - t < 6;
          return performance.now() - t < 3;
        };
        do {
          /* one bad step must not take the page with it: the reader would be
             left looking at text that is still visibility:hidden */
          try { steps[i++](); }
          catch (e) { if (window.console) console.warn("pryce: build step failed", e); }
        } while (i < steps.length && room());
        if (i < steps.length) return idle(slice, { timeout: 400 });
        /* a refresh of 123 triggers is the largest single piece of this work:
           it gets a frame of its own rather than riding on the last slice */
        idle(function () { ScrollTrigger.refresh(); measure(); }, { timeout: 600 });
        if (document.readyState === "complete") refreshSoon(60);
        else window.addEventListener("load", function () { refreshSoon(60); });
      })();
    }
    /* Building the page below the fold means splitting thirty headings and
       creating a hundred triggers: a few hundred layouts. Doing that while the
       hero is still animating is what the founder saw as the hero text
       stuttering. It waits for the hero to land now. */
    /* whichever comes first: the hero has landed and the page has been quiet for
       a moment, the reader scrolls, the tab becomes visible, or a safety timer */
    heroDone = function () { gsap.delayedCall(2.4, rest); };   /* a reader who stays on the hero is left alone */
    window.addEventListener("scroll", function onFirst() {
      window.removeEventListener("scroll", onFirst);
      rest();
    }, { passive: true, once: true });
    watchFrames();
    if (smoothWanted()) smoothOn();
    /* if the library did not arrive, the switch says off rather than lying */
    $$("[data-smooth]").forEach(function (b) { b.setAttribute("aria-pressed", lenis ? "true" : "false"); });
    curtainLift(function () { /* the hero reveal starts here; rest waits for it */ });
    /* whichever comes first: the curtain finishing, the tab becoming visible, or a timer.
       A hidden tab runs no animation frames, and the page below the fold cannot wait on one. */
    setTimeout(rest, 4200);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) rest(); });
  }

  /* The curtain starts the moment this script runs — it needs no fonts and no
     measurements, and waiting for them was most of the old opening delay. */
  curtainStart();
  if (document.fonts && document.fonts.status !== "loaded") {
    /* split after the faces arrive, so lines are measured in the real type — but never wait forever */
    var booted = false;
    var go = function () { if (!booted) { booted = true; boot(); } };
    document.fonts.ready.then(go);
    setTimeout(go, 1800);
  } else {
    boot();
  }
})();
