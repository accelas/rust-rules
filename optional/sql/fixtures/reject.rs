fn check() {
    for ddl in statements {
        db.query_one("SELECT 1 FROM sqlite_schema WHERE sql=?", [ddl], |_| Ok(()))?;
    }
    for key in keys {
        db.query_row(r#"select data from rows where id=?"#, [key], decode)?;
        tx.execute("INSERT INTO seen VALUES(?)", [key])?;
        let mut stmt = tx.prepare("  UPDATE rows SET seen=1 WHERE id=?")?;
        stmt.execute([key])?;
    }
}
