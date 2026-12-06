"use client";

import React, { useRef, useState } from "react";
import { FileSpreadsheet, FileText, Image as ImageIcon, Mic, UploadCloud, X } from "lucide-react";

interface UploadDropzoneProps {
  onFilesSelected: (files: File[]) => void;
}

export function UploadDropzone({ onFilesSelected }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [queuedFiles, setQueuedFiles] = useState<File[]>([]);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const arr = Array.from(files);
    setQueuedFiles((prev) => [...prev, ...arr]);
    onFilesSelected(arr);
  };

  const removeFile = (idx: number) => {
    setQueuedFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  return (
    <div className="my-3 rounded-xl border border-white/[0.08] bg-[#11141a] p-3.5">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-4 py-5 text-center transition ${
          isDragging
            ? "border-emerald-400 bg-emerald-500/10"
            : "border-white/[0.12] bg-[#090a0d] hover:border-emerald-500/40"
        }`}
      >
        <UploadCloud className="mb-2 h-6 w-6 text-emerald-400" />
        <div className="text-xs font-medium text-zinc-200">
          Drop BOQ (.xlsx), Vendor Quotes (.pdf/.xlsx), or Site Photo/Audio
        </div>
        <div className="mt-1 flex flex-wrap items-center justify-center gap-3 text-[11px] text-zinc-500">
          <span className="inline-flex items-center gap-1">
            <FileSpreadsheet className="h-3 w-3" /> BOQ
          </span>
          <span className="inline-flex items-center gap-1">
            <FileText className="h-3 w-3" /> Vendor PDF
          </span>
          <span className="inline-flex items-center gap-1">
            <ImageIcon className="h-3 w-3" /> Site Photo
          </span>
          <span className="inline-flex items-center gap-1">
            <Mic className="h-3 w-3" /> Voice Memo
          </span>
        </div>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".xlsx,.xls,.csv,.pdf,.docx,.doc,.png,.jpg,.jpeg,.webp,.wav,.mp3,.m4a,.ogg,.txt,.md,.json"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
      </div>

      {queuedFiles.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {queuedFiles.map((file, idx) => (
            <span
              key={`${file.name}-${idx}`}
              className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-800 px-2 py-1 text-[11px] text-zinc-200"
            >
              {file.name}
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  removeFile(idx);
                }}
                className="text-zinc-400 hover:text-zinc-100"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
