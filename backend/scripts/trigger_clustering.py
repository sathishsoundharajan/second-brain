
import asyncio

from backend.agents.clustering_agent import run_clustering
from backend.database import init_db


async def main():
    print("Initializing DB migration...")
    init_db()
    print("Running initial clustering process...")
    try:
        await run_clustering(n_clusters=5)
        print("Clustering complete.")
    except Exception as e:
        print(f"Error during clustering: {e}")

if __name__ == "__main__":
    asyncio.run(main())
