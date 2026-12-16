import { readFile } from "node:fs/promises";
import ts from "typescript";

const SRC = new URL("../src/", import.meta.url);

export async function resolve(specifier, context, next) {
  if (specifier.startsWith("@/")) specifier = new URL(specifier.slice(2), SRC).href;
  if (/^(\.|file:)/.test(specifier) && context.parentURL && !/\.[a-z]+$/i.test(specifier)) {
    for (const extension of [".ts", ".tsx"]) {
      try {
        const url = new URL(specifier + extension, context.parentURL);
        await readFile(url);
        return { url: url.href, shortCircuit: true };
      } catch {}
    }
  }
  return next(specifier, context);
}

export async function load(url, context, next) {
  if (/\.tsx?$/.test(url)) {
    const source = (await readFile(new URL(url), "utf8")).replaceAll("import.meta.env", "({})");
    return {
      format: "module",
      shortCircuit: true,
      source: ts.transpileModule(source, {
        compilerOptions: {
          target: ts.ScriptTarget.ES2022,
          module: ts.ModuleKind.ESNext,
          jsx: ts.JsxEmit.ReactJSX,
        },
        fileName: new URL(url).pathname,
      }).outputText,
    };
  }
  return next(url, context);
}
