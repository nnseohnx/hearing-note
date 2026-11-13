/** 받은 파일 내용(Blob)을 사용자의 컴퓨터에 fileName으로 저장한다. */
export function saveBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);

  // 잠깐 쓰고 지우는 링크를 만들어 눌러 준다 (브라우저가 내려받기를 시작하는 표준 방법)
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();

  // 내려받기가 시작된 뒤에 임시 주소를 지워 메모리를 돌려준다
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
