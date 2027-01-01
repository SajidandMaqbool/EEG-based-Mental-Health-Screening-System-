// US-12: checks an EDF/BDF header in the browser as soon as a file is selected.
// The server repeats the full check. Returns an error message, or null when fine.
export async function checkEegHeader(file) {
  const isEdf = /\.edf$/i.test(file.name);
  const isBdf = /\.bdf$/i.test(file.name);
  if (!isEdf && !isBdf) return null;
  if (file.size < 256) return "file is too small to be an EEG recording";

  const bytes = new Uint8Array(await file.slice(0, 256).arrayBuffer());
  const text = new TextDecoder("latin1").decode(bytes);
  const validStart = isEdf ? text[0] === "0" : bytes[0] === 0xff && text.slice(1, 8) === "BIOSEMI";
  if (!validStart) return "header is not a valid EDF/BDF header";

  const channels = Number(text.slice(252, 256).trim());
  if (!Number.isInteger(channels) || channels <= 0) return "channel count is unreadable";
  if (channels < 19) return `only ${channels} channels, at least 19 are required`;
  return null;
}
