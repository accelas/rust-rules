fn check() {
    let mut check = db.prepare("SELECT 1 FROM sqlite_schema WHERE sql=?")?;
    for ddl in statements {
        check.query_one([ddl], |_| Ok(()))?;
    }
    db.execute("DELETE FROM seen", [])?;
    for key in keys {
        let mut stmt = db.prepare_cached("SELECT data FROM rows WHERE id=?")?;
        stmt.query_row([key], decode)?;
        log.execute("record", [key])?;
    }
    for text in migrations {
        db.execute(text, [])?;
    }
}
