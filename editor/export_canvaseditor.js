/**
 * Convert standard Resume-Craft JSON into WindrunnerMax/CanvasEditor compatible
 * __sketching-storage payload JSON.
 */
(function (global) {
  function exportToCanvasEditorJSON(resume) {
    const FONT_FAMILY =
      "Inter,-apple-system,BlinkMacSystemFont,PingFang SC,Hiragino Sans GB,noto sans,Microsoft YaHei,Helvetica Neue,Helvetica,Arial,sans-serif";
    const style = resume.style || {};
    const BODY_SIZE = Math.round(((style.fontSizePt || 10.4) * 96) / 72);
    const TITLE_SIZE = BODY_SIZE + 3.5;
    const LINE_H = String(style.lineHeight || 1.48);
    const HEAD_INK = "#000000";
    const BODY_INK = style.bodyColor || "#333333";
    const CANVAS_X = 160;
    const CANVAS_Y = 30;
    const CANVAS_W = 793.7007874015749;
    const CANVAS_H = 1122.4818897637797;
    const LEFT_X = 186;
    const BOX_W = 742;

    const mCanvas = document.createElement("canvas");
    const mCtx = mCanvas.getContext("2d");
    const measure = (text, size, bold) => {
      mCtx.font = `${bold ? "bold " : ""}${size}px ${FONT_FAMILY}`;
      return mCtx.measureText(text || "").width;
    };

    const makeRow = (left, mid, right, midRatio = 0.46) => {
      const spW = measure(" ", BODY_SIZE, true);
      const lW = measure(left, BODY_SIZE, true);
      const mW = measure(mid, BODY_SIZE, true);
      const rW = measure(right, BODY_SIZE, true);
      const usableW = BOX_W - 4;
      const midStart = Math.max(lW + 16, Math.min(usableW * midRatio, usableW - rW - mW - 16));
      const n1 = Math.max(2, Math.round((midStart - lW) / spW));
      const curW = lW + n1 * spW + mW;
      const n2 = Math.max(2, Math.floor((usableW - curW - rW) / spW));
      return {
        chars: [{ char: `${left}${" ".repeat(n1)}${mid}${" ".repeat(n2)}${right}`, config: { SIZE: BODY_SIZE, WEIGHT: "bold", COLOR: HEAD_INK } }],
        config: { LINE_HEIGHT: LINE_H },
      };
    };

    const makeHeader = (title) => [
      { chars: [{ char: title, config: { SIZE: TITLE_SIZE, WEIGHT: "bold", COLOR: HEAD_INK } }], config: { LINE_HEIGHT: "1.15" } },
      { chars: [], config: { DIVIDING_LINE: "true" } },
    ];

    const toOrigin = (lines) =>
      lines.map((ln) =>
        ln.config && ln.config.DIVIDING_LINE === "true"
          ? { "dividing-line": true, children: [{ text: "" }] }
          : {
              children: (ln.chars || []).map((seg) => ({
                text: seg.char || "",
                ...(seg.config && seg.config.WEIGHT === "bold" ? { bold: true } : {}),
                ...(seg.config && seg.config.SIZE ? { "font-base": { fontSize: seg.config.SIZE } } : {}),
              })),
            }
      );

    const estH = (lines) => {
      let h = 10;
      for (const ln of lines) {
        if (ln.config && ln.config.DIVIDING_LINE === "true") {
          h += 12;
          continue;
        }
        const txt = (ln.chars || []).map((c) => c.char || "").join("");
        const w = measure(txt, BODY_SIZE, false);
        const wraps = Math.max(1, Math.ceil(w / (BOX_W - 14)));
        h += wraps * BODY_SIZE * parseFloat(LINE_H);
      }
      return Math.ceil(h + 8);
    };

    const children = [];
    const deltaSetLike = {
      ROOT: { x: -999999, y: -999999, z: 0, id: "ROOT", key: "entry", width: 0, height: 0, attrs: {}, children },
    };

    const basics = resume.basics || {};
    if (basics.photo && style.showPhoto !== false) {
      deltaSetLike.photoBlock = {
        x: 826, y: 34, z: 0, id: "photoBlock", key: "image", width: 102, height: 112,
        attrs: { src: basics.photo, mode: "COVER" }, children: [],
      };
      children.push("photoBlock");
    }

    const nameW = Math.ceil(measure(basics.name || "", 25, true) + 24);
    const nameLines = [{ chars: [{ char: basics.name || "", config: { WEIGHT: "bold", SIZE: 25, COLOR: HEAD_INK } }], config: { LINE_HEIGHT: "1.2" } }];
    deltaSetLike.nameBlock = {
      x: Math.round(CANVAS_X + CANVAS_W / 2 - nameW / 2), y: 44, z: 0, id: "nameBlock", key: "text", width: nameW, height: 42,
      attrs: { DATA: JSON.stringify(nameLines), ORIGIN_DATA: JSON.stringify(toOrigin(nameLines)) }, children: [],
    };
    children.push("nameBlock");

    const infoText = (basics.meta || []).join(" ｜ ");
    const infoW = Math.ceil(measure(infoText, 14, false) + 24);
    const infoLines = [{ chars: [{ char: infoText, config: { SIZE: 14, COLOR: BODY_INK } }], config: { LINE_HEIGHT: "1.3" } }];
    deltaSetLike.infoBlock = {
      x: Math.round(CANVAS_X + CANVAS_W / 2 - infoW / 2), y: 88, z: 0, id: "infoBlock", key: "text", width: infoW, height: 30,
      attrs: { DATA: JSON.stringify(infoLines), ORIGIN_DATA: JSON.stringify(toOrigin(infoLines)) }, children: [],
    };
    children.push("infoBlock");

    let curY = 138;
    const GAP = 18;
    const addBlock = (id, lines) => {
      const h = estH(lines);
      deltaSetLike[id] = {
        x: LEFT_X, y: curY, z: 0, id, key: "text", width: BOX_W, height: h,
        attrs: { DATA: JSON.stringify(lines), ORIGIN_DATA: JSON.stringify(toOrigin(lines)) }, children: [],
      };
      children.push(id);
      curY += h + GAP;
    };

    // Education
    const eduLines = [...makeHeader("教育经历")];
    (resume.education || []).forEach((ed) => {
      eduLines.push(makeRow(ed.school, ed.major, ed.period, 0.28));
      (ed.details || []).forEach((dt) => {
        eduLines.push({
          chars: [
            { char: `${dt.label}：`, config: { WEIGHT: "bold", SIZE: BODY_SIZE, COLOR: HEAD_INK } },
            { char: dt.value, config: { SIZE: BODY_SIZE, COLOR: BODY_INK } },
          ],
          config: { LINE_HEIGHT: LINE_H },
        });
      });
    });
    addBlock("secEdu", eduLines);

    // Sections
    (resume.sections || []).forEach((sec, si) => {
      const lines = [...makeHeader(sec.title)];
      (sec.items || []).forEach((it, ii) => {
        if (ii > 0) lines.push({ chars: [{ char: " ", config: { SIZE: 4 } }], config: { LINE_HEIGHT: "1.0" } });
        lines.push(makeRow(it.org, it.role, it.period, 0.48));
        (it.bullets || []).forEach((b) => {
          lines.push({
            chars: [
              { char: `• ${b.label}：`, config: { WEIGHT: "bold", SIZE: BODY_SIZE, COLOR: HEAD_INK } },
              { char: b.text, config: { SIZE: BODY_SIZE, COLOR: BODY_INK } },
            ],
            config: { LINE_HEIGHT: LINE_H },
          });
        });
      });
      addBlock(`sec_${si}`, lines);
    });

    // Skills
    if (resume.skills && resume.skills.length) {
      const skLines = [...makeHeader("个人技能")];
      resume.skills.forEach((sk) => {
        skLines.push({
          chars: [
            { char: `• ${sk.label}：`, config: { WEIGHT: "bold", SIZE: BODY_SIZE, COLOR: HEAD_INK } },
            { char: sk.text, config: { SIZE: BODY_SIZE, COLOR: BODY_INK } },
          ],
          config: { LINE_HEIGHT: LINE_H },
        });
      });
      addBlock("secSkill", skLines);
    }

    return {
      origin: { x: CANVAS_X, y: CANVAS_Y, width: CANVAS_W, height: CANVAS_H, deltaSetLike },
      expire: null,
    };
  }

  global.exportToCanvasEditorJSON = exportToCanvasEditorJSON;
})(window);
