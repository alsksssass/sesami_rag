#!/usr/bin/env python3
"""
Skill Charts Builder - 독립 실행 스크립트 (원격 ChromaDB 서버용)

skill_charts.csv를 원격 ChromaDB 서버에 저장하는 독립 실행 스크립트
⚠️ 실행 시 기존 데이터를 무조건 삭제하고 새로 생성합니다.

Usage:
    # ChromaDB 서버에서 실행 (localhost:8000)
    python server/skill_charts_builder.py --skill-charts skill_charts.csv
    python server/skill_charts_builder.py --skill-charts skill_charts.csv --force
"""

import os
import sys
import csv
import logging
import argparse
import time
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings

# 환경변수에서 기본값 가져오기
try:
    from shared.config import settings
except ImportError:
    settings = None

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


class SkillChartsBuilder:
    """
    Skill Charts를 원격 ChromaDB 서버에 구축하는 독립 실행 스크립트

    ⚠️ 무조건 기존 컬렉션을 삭제하고 새로 생성합니다.
    ⚠️ ChromaDB 서버의 기본 임베딩 함수를 사용합니다 (모델 불필요).
    """

    def __init__(self):
        self.collection_name = "skill_charts"

    def build(self, skill_charts_path: str, chromadb_host: str = "localhost", chromadb_port: int = 8000, force: bool = False) -> dict[str, Any]:
        """
        Skill Charts RAG 구축 실행

        Args:
            skill_charts_path: skill_charts.csv 파일 경로
            chromadb_host: ChromaDB 서버 호스트 (기본값: localhost)
            chromadb_port: ChromaDB 서버 포트 (기본값: 8000)
            force: 강제 실행 플래그 (기본값: False, 사용자 확인 없이 삭제)

        Returns:
            {
                "status": "success" | "failed",
                "total_skills": int,
                "categories": list[str],
                "collection_name": str,
                "message": str
            }
        """
        logger.info("=" * 60)
        logger.info("🔨 Skill Charts Builder - 원격 ChromaDB 서버 모드")
        logger.info("=" * 60)
        logger.info(f"📂 Skill Charts: {skill_charts_path}")
        logger.info(f"🌐 ChromaDB Server: {chromadb_host}:{chromadb_port}")
        logger.info(f"📦 Embedding: ChromaDB 서버 기본 임베딩 함수 사용")

        # 파일 경로 검증
        skill_charts_file = Path(skill_charts_path)
        if not skill_charts_file.exists():
            error_msg = f"❌ Skill charts file not found: {skill_charts_path}"
            logger.error(error_msg)
            return {
                "status": "failed",
                "total_skills": 0,
                "categories": [],
                "collection_name": "",
                "error": error_msg,
            }

        try:
            # CSV 파싱
            skills_data = self._parse_skill_charts(skill_charts_path)

            # ChromaDB 클라이언트 연결 (원격 서버)
            logger.info(f"🔧 ChromaDB 클라이언트 연결 중...")
            client = chromadb.HttpClient(
                host=chromadb_host,
                port=chromadb_port,
                settings=Settings(
                    allow_reset=True,
                    anonymized_telemetry=False,
                ),
            )

            # 서버 heartbeat 확인
            try:
                heartbeat = client.heartbeat()
                logger.info(f"✅ ChromaDB 서버 연결 성공 (heartbeat: {heartbeat}ns)")
            except Exception as e:
                error_msg = f"❌ ChromaDB 서버 연결 실패: {e}"
                logger.error(error_msg)
                return {
                    "status": "failed",
                    "total_skills": 0,
                    "categories": [],
                    "collection_name": "",
                    "error": error_msg,
                }

            # ⚠️ 기존 컬렉션 강제 삭제
            self._force_delete_collection(client, force)

            # 새 컬렉션 생성 (서버의 기본 임베딩 함수 사용)
            logger.info(f"🆕 새 '{self.collection_name}' 컬렉션 생성")
            collection = client.create_collection(
                name=self.collection_name,
                metadata={"description": "Skill charts collection (server-side embedding)"}
            )

            # 데이터 저장 (임베딩은 ChromaDB 서버가 자동 생성)
            self._store_skills(skills_data, collection)

            # 카테고리 통계
            categories = list(set([skill["category"] for skill in skills_data]))

            logger.info("=" * 60)
            logger.info(f"✅ Skill Charts 구축 완료!")
            logger.info(f"   - 총 스킬: {len(skills_data)}개")
            logger.info(f"   - 카테고리: {len(categories)}개")
            logger.info(f"   - 컬렉션: {self.collection_name}")
            logger.info(f"   - 서버: {chromadb_host}:{chromadb_port}")
            logger.info("=" * 60)

            return {
                "status": "success",
                "total_skills": len(skills_data),
                "categories": categories,
                "collection_name": self.collection_name,
                "message": "Skill charts successfully built on remote ChromaDB server"
            }

        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            logger.error(f"❌ SkillChartsBuilder 실패: {e}")
            logger.error(f"   상세 에러:\n{error_trace}")
            return {
                "status": "failed",
                "total_skills": 0,
                "categories": [],
                "collection_name": "",
                "error": str(e),
            }

    def _force_delete_collection(self, client: chromadb.ClientAPI, force: bool):
        """
        기존 컬렉션 강제 삭제

        Args:
            client: ChromaDB 클라이언트
            force: 사용자 확인 없이 삭제할지 여부
        """
        try:
            # 컬렉션 존재 여부 확인
            existing_collections = [col.name for col in client.list_collections()]

            if self.collection_name not in existing_collections:
                logger.info(f"ℹ️ '{self.collection_name}' 컬렉션 없음 (새로 생성 예정)")
                return

            # 기존 컬렉션 발견
            collection = client.get_collection(name=self.collection_name)
            count = collection.count()

            logger.warning(f"⚠️ 기존 '{self.collection_name}' 컬렉션 발견 (데이터: {count}개)")

            # 사용자 확인 (force 플래그가 없는 경우)
            if not force:
                logger.warning("🚨 기존 데이터를 삭제하고 새로 생성합니다.")
                response = input("   계속 진행하시겠습니까? (yes/no): ").strip().lower()
                if response not in ["yes", "y"]:
                    logger.info("❌ 사용자가 작업을 취소했습니다.")
                    sys.exit(0)

            # 컬렉션 삭제
            logger.info(f"🗑️ 기존 '{self.collection_name}' 컬렉션 삭제 중...")
            client.delete_collection(name=self.collection_name)
            logger.info(f"✅ 기존 컬렉션 삭제 완료")

        except Exception as e:
            logger.warning(f"⚠️ 컬렉션 삭제 실패 (무시): {e}")

    def _parse_skill_charts(self, csv_path: str) -> list[dict[str, Any]]:
        """
        skill_charts.csv 파싱

        Returns:
            list of skill dictionaries
        """
        skills_data = []

        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            for row in reader:
                # 각 스킬을 하나의 문서로 저장
                skill = {
                    "category": row["category"],
                    "subcategory": row["subcategory"],
                    "skill_name": row["skill_name"],
                    "level": row["level"],
                    "base_score": int(row["base_score"]),
                    "description": row["description"],
                    "evidence_examples": row["evidence_examples"],
                    "developer_type": row["developer_type"],
                }

                skills_data.append(skill)

        logger.info(f"📂 {len(skills_data)}개 스킬 파싱 완료")
        return skills_data

    def _store_skills(
        self, skills_data: list[dict[str, Any]], collection: chromadb.Collection
    ):
        """
        스킬 데이터를 ChromaDB에 저장

        ⚠️ 임베딩은 ChromaDB 서버가 자동으로 생성합니다.
        """
        documents = []
        metadatas = []
        ids = []

        for idx, skill in enumerate(skills_data):
            # 임베딩할 텍스트: 스킬명 + 설명 + 증거 예시
            doc_text = (
                f"{skill['skill_name']} ({skill['level']})\n"
                f"Category: {skill['category']} > {skill['subcategory']}\n"
                f"Description: {skill['description']}\n"
                f"Evidence: {skill['evidence_examples']}"
            )

            documents.append(doc_text)

            # 메타데이터 (ChromaDB는 모든 값을 문자열로 변환 필요)
            metadatas.append(
                {
                    "category": str(skill["category"]),
                    "subcategory": str(skill["subcategory"]),
                    "skill_name": str(skill["skill_name"]),
                    "level": str(skill["level"]),
                    "base_score": str(skill["base_score"]),  # 숫자를 문자열로 변환
                    "developer_type": str(skill["developer_type"]),
                }
            )

            # 고유 ID
            desc_hash = abs(hash(skill["description"])) % 10000
            skill_id = (
                f"{skill['category']}_{skill['subcategory']}_"
                f"{skill['skill_name']}_{skill['level']}_{desc_hash}"
            ).replace(" ", "_").replace("/", "_").replace("(", "").replace(")", "")

            ids.append(skill_id)

        # 배치 크기로 저장 (임베딩은 서버가 자동 생성)
        # 배치 크기를 늘려서 네트워크 요청 횟수 감소 (성능 개선)
        batch_size = 300  # 100 → 300으로 증가 (네트워크 요청 3배 감소)
        total_batches = (len(documents) + batch_size - 1) // batch_size
        
        logger.info(f"📦 총 {len(documents)}개 스킬을 {total_batches}개 배치로 저장 (배치 크기: {batch_size})")
        
        start_time = time.time()
        for i in range(0, len(documents), batch_size):
            batch_start_time = time.time()
            batch_docs = documents[i : i + batch_size]
            batch_metas = metadatas[i : i + batch_size]
            batch_ids = ids[i : i + batch_size]
            batch_num = i // batch_size + 1

            # ChromaDB에 저장 (embeddings 파라미터 없음 → 서버가 자동 생성)
            try:
                collection.add(
                    documents=batch_docs,
                    metadatas=batch_metas,
                    ids=batch_ids,
                    # embeddings는 ChromaDB 서버가 자동으로 생성
                )
                batch_elapsed = time.time() - batch_start_time
                elapsed_total = time.time() - start_time
                avg_time_per_batch = elapsed_total / batch_num
                remaining_batches = total_batches - batch_num
                estimated_remaining = avg_time_per_batch * remaining_batches
                
                logger.info(
                    f"📊 [{batch_num}/{total_batches}] {i + len(batch_docs)}/{len(documents)} 스킬 저장 완료 "
                    f"(배치: {batch_elapsed:.1f}s, 총: {elapsed_total:.1f}s, 예상 남은 시간: {estimated_remaining:.1f}s)"
                )
            except Exception as e:
                logger.error(f"❌ ChromaDB 저장 실패 (배치 {batch_num}/{total_batches}): {e}")
                logger.error(f"   첫 번째 메타데이터 샘플: {batch_metas[0] if batch_metas else 'None'}")
                raise

        total_elapsed = time.time() - start_time
        logger.info(f"✅ {len(documents)}개 스킬 ChromaDB 저장 완료 (총 소요 시간: {total_elapsed:.1f}초, 평균: {total_elapsed/len(documents)*1000:.1f}ms/스킬)")


def main():
    """메인 함수"""
    # 환경변수에서 기본값 가져오기
    default_host = os.getenv("CHROMADB_HOST", "localhost")
    default_port = int(os.getenv("CHROMADB_PORT", "8000"))
    default_skill_charts = "skill_charts.csv"
    
    # settings에서 가져오기 (있는 경우)
    if settings:
        if hasattr(settings, "CHROMADB_HOST") and settings.CHROMADB_HOST:
            default_host = settings.CHROMADB_HOST
        if hasattr(settings, "CHROMADB_PORT") and settings.CHROMADB_PORT:
            default_port = settings.CHROMADB_PORT
    
    parser = argparse.ArgumentParser(
        description="Skill Charts Builder - 원격 ChromaDB 서버에 스킬 차트 저장 (기존 데이터 강제 삭제)"
    )
    parser.add_argument(
        "--skill-charts",
        type=str,
        required=False,
        default=default_skill_charts,
        help=f"skill_charts.csv 파일 경로 (기본값: {default_skill_charts})",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=default_host,
        help=f"ChromaDB 서버 호스트 (기본값: {default_host})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=default_port,
        help=f"ChromaDB 서버 포트 (기본값: {default_port})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="사용자 확인 없이 기존 데이터 삭제 및 재생성",
    )

    args = parser.parse_args()

    # 빌더 실행
    builder = SkillChartsBuilder()
    result = builder.build(
        skill_charts_path=args.skill_charts,
        chromadb_host=args.host,
        chromadb_port=args.port,
        force=args.force,
    )

    # 결과 출력
    if result["status"] == "success":
        logger.info(f"🎉 성공: {result['message']}")
        sys.exit(0)
    else:
        logger.error(f"💥 실패: {result.get('error', 'Unknown error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

