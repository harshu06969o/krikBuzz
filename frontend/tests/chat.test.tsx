import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { MessageText } from '../src/features/fans/Fans';
it('renders untrusted chat as text', () => {
  const markup = '<img src=x onerror=alert(1)>';
  const { container } = render(<MessageText text={markup} />);
  expect(screen.getByText(markup)).toBeVisible();
  expect(container.querySelector('img')).toBeNull();
});
