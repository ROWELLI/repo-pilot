def classify_query(question: str) -> str:
    normalized = question.lower()

    if any(keyword in normalized for keyword in ["어떤 문서", "무슨 문서", "확인할 수", "볼 수 있는 문서", "인덱싱", "수집된", "참고 가능"]):
        return "indexed_sources"
    if any(keyword in normalized for keyword in ["최근", "변경", "pr", "issue", "커밋", "업데이트", "릴리즈"]):
        return "recent_changes"
    if any(keyword in normalized for keyword in ["어디", "위치", "로직", "함수", "컴포넌트", "파일", "클래스", "코드", "내용", "역할", "설명", "무슨"]):
        return "code_location"
    if any(keyword in normalized for keyword in ["구조", "폴더", "모듈", "요약", "개요", "아키텍처"]):
        return "repository_summary"
    if any(keyword in normalized for keyword in ["기여", "온보딩", "처음", "순서", "시작", "읽어", "입문"]):
        return "onboarding"
    return "document_qa"
