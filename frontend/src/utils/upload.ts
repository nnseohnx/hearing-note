/** 서버가 받는 한도(250MB). 한참 올린 뒤에 실패하지 않게 올리기 전에 본다 */
export const MAX_UPLOAD_BYTES = 250 * 1024 * 1024;

/**
 * 고른 파일을 올릴 수 있는지 보고, 안 되면 이유와 할 일을 말하는 문장을 돌려준다. 괜찮으면 빈 글자.
 * 파일 칸 바로 아래에 보여 주고 초점을 파일 칸으로 옮기므로, 무엇이 왜 안 되는지를 문장 안에서 말한다.
 */
export function pdfFileError(pdf: FormDataEntryValue | null): string {
  // 파일 칸이 비어 있으면 브라우저는 이름이 빈 File 을 담는다
  if (!(pdf instanceof File) || pdf.name === "") {
    return "아직 고른 파일이 없습니다. 파일 칸에서 PDF 파일을 골라 주세요.";
  }
  if (!pdf.name.toLowerCase().endsWith(".pdf")) {
    return `고른 파일(${pdf.name})은 PDF가 아닙니다. PDF 파일만 올릴 수 있습니다. 다른 파일을 골라 주세요.`;
  }
  if (pdf.size >= MAX_UPLOAD_BYTES) {
    return `고른 파일(${pdf.name})은 250MB를 넘어 올릴 수 없습니다. 250MB보다 작은 PDF를 골라 주세요.`;
  }
  return "";
}
