use crate::owner::BATCH_LIMIT;
const OTHER_LIMIT: usize = 256;

#[cfg(test)]
mod tests {
    const BATCH_LIMIT: usize = 16;
}

impl Reader {
    const BATCH_LIMIT: usize = 512;
}
