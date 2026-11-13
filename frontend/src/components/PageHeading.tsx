import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { isFirstScreen } from "../hooks/firstScreen";

interface PageHeadingProps {
  /** 브라우저 탭에 보이는 제목(document.title) */
  title: string;
  children: ReactNode;
}

/**
 * 화면마다 하나만 있는 큰 제목(h1).
 * 이 앱은 화면을 새로 불러오지 않고 내용만 바꾸므로, 화면이 바뀌었다는 것을 스크린리더가 알 수 없다.
 * 그래서 화면이 바뀔 때마다 탭 제목을 바꾸고 초점을 이 제목으로 옮겨, 새 화면을 처음부터 읽게 한다.
 */
export function PageHeading({ title, children }: PageHeadingProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const location = useLocation();
  // 제목이 처음 그려질 때의 화면 이름만 기억한다 (목차 링크로 쪽 안에서 움직일 때는 초점을 뺏지 않으려고)
  const keyAtMount = useRef(location.key);

  useEffect(() => {
    document.title = title;
  }, [title]);

  useEffect(() => {
    if (isFirstScreen(keyAtMount.current)) return;
    heading.current?.focus();
  }, []);

  return (
    <h1 ref={heading} tabIndex={-1}>
      {children}
    </h1>
  );
}
