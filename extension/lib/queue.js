let tail = Promise.resolve();

export function enqueue(task) {
  const result = tail.then(task);
  tail = result.catch((error) => console.error(error));
  return result;
}

export function queued(handler) {
  return (...args) => {
    enqueue(() => handler(...args)).catch(() => {});
  };
}
