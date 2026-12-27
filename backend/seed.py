
from sqlalchemy.dialects.postgresql import insert

from backend.database import engine
from backend.models import Restaurant, Dish
from backend.data_loader import RESTAURANTS, DISHES


def upsert_records(connection, model, records):
    table = model.__table__

    # Insert records in batches of 500.
    for start in range(0, len(records), 500):
        batch = records[start:start + 500]

        statement = insert(table).values(batch)

        update_values = {
            column.name: getattr(statement.excluded, column.name)
            for column in table.columns
            if column.name != "id"
        }

        statement = statement.on_conflict_do_update(
            index_elements=["id"],
            set_=update_values
        )

        connection.execute(statement)


def seed_database():
    with engine.begin() as connection:
        # Restaurants first because dishes reference them.
        upsert_records(connection, Restaurant, RESTAURANTS)

        # Then insert or update dishes.
        upsert_records(connection, Dish, DISHES)

    print("Dataset imported successfully!")
    print(f"Restaurants processed: {len(RESTAURANTS)}")
    print(f"Dishes processed: {len(DISHES)}")


if __name__ == "__main__":
    seed_database()
