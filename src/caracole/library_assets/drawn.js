// The last of index.html's scripts: the page is drawn, its first screen at least, so it shows (library.css keeps it
// unseen until then); the rest of a long list (library.js fill) is drawn once that is painted, in a task after the
// frame, unless the page is held (window.caracoleHoldFill, the tests').
document.body.classList.remove("drawing");
(() => {
  const library = window.caracoleLibrary;
  if (!library || window.caracoleHoldFill === true) return;
  const later = () => setTimeout(library.fill, 0);
  if (document.visibilityState === "hidden") later();  // no frame is made for a page out of sight
  else requestAnimationFrame(later);
})();
