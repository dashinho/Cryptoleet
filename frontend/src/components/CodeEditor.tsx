import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import { cpp } from '@codemirror/lang-cpp';
import { python } from '@codemirror/lang-python';
import { bracketMatching, HighlightStyle, indentOnInput, indentUnit, syntaxHighlighting } from '@codemirror/language';
import { Compartment, EditorState, type Extension } from '@codemirror/state';
import { drawSelection, EditorView, highlightActiveLine, highlightActiveLineGutter, keymap, lineNumbers } from '@codemirror/view';
import { tags as t } from '@lezer/highlight';
import { useEffect, useRef } from 'react';

const theme = EditorView.theme(
  {
    '&': { backgroundColor: 'transparent', color: '#e8eaed', fontSize: '13px' },
    '.cm-content': { fontFamily: "'IBM Plex Mono', 'Cascadia Mono', Consolas, monospace", padding: '12px 0', caretColor: '#f5a524' },
    '.cm-scroller': { fontFamily: "'IBM Plex Mono', 'Cascadia Mono', Consolas, monospace", lineHeight: '1.7' },
    '.cm-gutters': { backgroundColor: 'transparent', color: '#4a5260', border: 'none' },
    '.cm-activeLine': { backgroundColor: 'rgba(255,255,255,0.03)' },
    '.cm-activeLineGutter': { backgroundColor: 'transparent', color: '#9aa3b0' },
    '&.cm-focused .cm-cursor': { borderLeftColor: '#f5a524' },
    '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, ::selection': { backgroundColor: 'rgba(245,165,36,0.22)' },
  },
  { dark: true },
);

const highlight = HighlightStyle.define([
  { tag: [t.keyword, t.controlKeyword, t.operatorKeyword, t.modifier], color: '#c792ea' },
  { tag: [t.function(t.variableName), t.function(t.propertyName)], color: '#82aaff' },
  { tag: [t.string, t.special(t.string)], color: '#f5a524' },
  { tag: [t.number, t.bool, t.null], color: '#f78c6c' },
  { tag: [t.comment, t.lineComment, t.blockComment], color: '#7a8391', fontStyle: 'italic' },
  { tag: [t.typeName, t.className, t.processingInstruction], color: '#89ddff' },
]);

function languageExtension(lang: string): Extension {
  if (lang === 'python3') return [python(), indentUnit.of('    ')];
  if (lang === 'cpp17') return [cpp(), indentUnit.of('    ')];
  return [];
}

export function CodeEditor({
  docKey,
  initialDoc,
  lang,
  onChange,
  onRunShortcut,
  readOnly = false,
  label,
}: {
  docKey: string;
  initialDoc: string;
  lang: string;
  onChange: (doc: string) => void;
  onRunShortcut?: () => void;
  readOnly?: boolean;
  label: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange);
  const onRunRef = useRef(onRunShortcut);
  const readOnlyConf = useRef(new Compartment());
  onChangeRef.current = onChange;
  onRunRef.current = onRunShortcut;

  useEffect(() => {
    if (!host.current) return;
    const state = EditorState.create({
      doc: initialDoc,
      extensions: [
        lineNumbers(),
        highlightActiveLineGutter(),
        highlightActiveLine(),
        history(),
        drawSelection(),
        indentOnInput(),
        bracketMatching(),
        syntaxHighlighting(highlight),
        keymap.of([
          { key: 'Mod-Enter', run: () => (onRunRef.current?.(), true) },
          indentWithTab,
          ...defaultKeymap,
          ...historyKeymap,
        ]),
        languageExtension(lang),
        theme,
        readOnlyConf.current.of([EditorState.readOnly.of(readOnly), EditorView.editable.of(!readOnly)]),
        EditorView.contentAttributes.of({ 'aria-label': label }),
        EditorView.updateListener.of((u) => {
          if (u.docChanged) onChangeRef.current(u.state.doc.toString());
        }),
      ],
    });
    const v = new EditorView({ state, parent: host.current });
    view.current = v;
    return () => {
      v.destroy();
      view.current = null;
    };
    // A new document (problem or language) recreates the editor; initialDoc is read only then.
    // readOnly is switched in place below, so solving doesn't reset what's on screen.
  }, [docKey, lang, label]);

  useEffect(() => {
    view.current?.dispatch({ effects: readOnlyConf.current.reconfigure([EditorState.readOnly.of(readOnly), EditorView.editable.of(!readOnly)]) });
  }, [readOnly]);

  return <div ref={host} className="h-full min-h-0 overflow-hidden" />;
}
