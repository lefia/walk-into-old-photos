"use strict";

function element(tag, { className = "", text } = {}) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function link(label, url) {
  const node = element("a", { text: label });
  // Source metadata is text. Only allow normal web links.
  if (/^https?:\/\//i.test(url)) node.href = url;
  return node;
}

function fact(list, title, value) {
  list.append(element("dt", { text: title }));
  const detail = element("dd");
  detail.append(value);
  list.append(detail);
}

function photoView(photo) {
  const media = element("div", { className: "media" });
  const frame = element("div", { className: "media-frame" });
  const still = element("img", { className: "still" });
  still.alt = photo.title;
  still.src = photo.image;
  frame.append(still);
  media.append(frame);

  const modes = [["25d", "播放 2.5D 影片"], ["dynamic", "播放動態影片"]];
  const buttons = element("div", { className: "media-actions" });
  const returnButton = element("button", { className: "secondary", text: "回到照片" });
  returnButton.type = "button";
  returnButton.hidden = true;
  const status = element("p", { className: "media-status" });
  status.setAttribute("role", "status");
  let video;
  let activeButton;

  function showStill() {
    if (video) {
      video.pause();
      video.remove();
      video = undefined;
      activeButton.setAttribute("aria-pressed", "false");
    }
    still.hidden = false;
    returnButton.hidden = true;
    status.textContent = "";
  }

  returnButton.addEventListener("click", () => {
    showStill();
    activeButton.focus();
  });

  for (const [mode, label] of modes) {
    if (!photo.videos[mode]) continue;
    const button = element("button", { text: label });
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => {
      showStill();
      activeButton = button;
      button.setAttribute("aria-pressed", "true");
      const player = element("video");
      player.controls = true;
      player.playsInline = true;
      player.setAttribute("aria-label", `${photo.title} · ${label}`);
      player.src = photo.videos[mode];
      player.addEventListener("play", () => {
        for (const other of document.querySelectorAll(".media-frame video")) {
          if (other !== player) other.pause();
        }
      });
      player.addEventListener("error", () => {
        if (video !== player) return;
        showStill();
        status.textContent = "目前無法播放影片，已切回照片。";
      });
      video = player;
      still.hidden = true;
      frame.append(player);
      returnButton.hidden = false;
      player.play().catch(() => {
        if (video === player) status.textContent = "請按影片上的播放鍵。";
      });
    });
    buttons.append(button);
  }

  if (buttons.childElementCount) {
    buttons.append(returnButton);
    media.append(buttons, status);
  }
  if (photo.videos.dynamic) {
    media.append(element("p", { className: "ai-note", text: "背景部分為 AI 生成，人物未經生成" }));
  }
  return media;
}

function cardView(photo, index) {
  const card = element("article", { className: "card" });
  const archive = element("section", { className: "archive" });
  const details = element("div", { className: "archive-details" });
  const title = element("h2", { text: photo.title });
  title.id = `photo-${index + 1}`;
  const archiveLabel = element("p", { className: "archive-label", text: "照片檔案" });
  card.setAttribute("aria-labelledby", title.id);
  details.append(archiveLabel, title);

  const facts = element("dl", { className: "facts" });
  fact(facts, "年代", String(photo.year));
  fact(facts, "地點", photo.place || "地點未記載");
  // Show the holding institution only when a verified catalog record exists (src/album.py HOLDINGS).
  if (photo.holding) fact(facts, "館藏機構", link(photo.holding.name, photo.holding.url));
  details.append(facts);
  if (photo.caption) details.append(element("p", { className: "caption", text: photo.caption }));
  const credit = element("p", { className: "credit" });
  credit.append(`${photo.author} · ${photo.license} · `, link("照片來源", photo.url));
  details.append(credit);
  archive.append(photoView(photo), details);

  const story = element("section", { className: "story" });
  const storyHeading = element("h3", { text: "這段時光由您來說" });
  storyHeading.id = `story-${index + 1}`;
  story.setAttribute("aria-labelledby", storyHeading.id);
  const lines = element("div", { className: "write-lines" });
  lines.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 4; i++) lines.append(element("span"));
  story.append(storyHeading, lines);

  const prompts = element("section", { className: "prompts" });
  const questions = element("ul");
  for (const question of photo.questions) questions.append(element("li", { text: question }));
  prompts.append(element("h3", { text: "一起聊聊" }), questions);

  const printGuide = document.querySelector(".front-guide").cloneNode(true);
  printGuide.classList.replace("front-guide", "print-guide");
  printGuide.removeAttribute("aria-labelledby");
  printGuide.querySelector("h2").removeAttribute("id");
  card.append(archive, prompts, story, printGuide);
  return card;
}

const album = document.querySelector("#album");
for (const [index, photo] of (window.ALBUM || []).entries()) album.append(cardView(photo, index));
const printButton = document.querySelector("#print-album");
if (album.childElementCount) {
  printButton.hidden = false;
  printButton.addEventListener("click", () => window.print());
}
