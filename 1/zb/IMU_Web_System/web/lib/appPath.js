const metadata = name => globalThis.document?.querySelector(`meta[name="${name}"]`)?.content;
export const classroom = metadata("app-profile") === "classroom";
const base = metadata("app-base") || "";

export const appPath = path => base + path;
