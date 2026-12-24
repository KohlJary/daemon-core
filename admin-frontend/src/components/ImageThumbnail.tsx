/**
 * ImageThumbnail - Clickable thumbnail with lightbox for generated images
 *
 * Renders a small preview that expands to full size on click.
 */

import React, { useState } from 'react';
import './ImageThumbnail.css';

interface ImageThumbnailProps {
  src: string;
  alt?: string;
  width?: number;
  height?: number;
  style?: string;
  purpose?: string;
  className?: string;
}

export const ImageThumbnail: React.FC<ImageThumbnailProps> = ({
  src,
  alt = 'Generated image',
  width,
  height,
  style,
  purpose,
  className = '',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  const handleOpen = () => setIsOpen(true);
  const handleClose = () => setIsOpen(false);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      handleClose();
    }
  };

  const handleImageLoad = () => setIsLoading(false);
  const handleImageError = () => {
    setIsLoading(false);
    setHasError(true);
  };

  if (hasError) {
    return (
      <div className={`image-thumbnail error ${className}`}>
        <span className="error-icon">!</span>
        <span className="error-text">Image unavailable</span>
      </div>
    );
  }

  return (
    <>
      {/* Thumbnail */}
      <div
        className={`image-thumbnail ${className}`}
        onClick={handleOpen}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === 'Enter' && handleOpen()}
        title="Click to expand"
      >
        {isLoading && <div className="thumbnail-loading">...</div>}
        <img
          src={src}
          alt={alt}
          onLoad={handleImageLoad}
          onError={handleImageError}
          style={{ display: isLoading ? 'none' : 'block' }}
        />
        <div className="thumbnail-overlay">
          <span className="expand-icon">+</span>
        </div>
        {(style || purpose) && (
          <div className="thumbnail-meta">
            {style && <span className="meta-style">{style}</span>}
            {purpose && <span className="meta-purpose">{purpose}</span>}
          </div>
        )}
      </div>

      {/* Lightbox */}
      {isOpen && (
        <div
          className="image-lightbox"
          onClick={handleClose}
          onKeyDown={handleKeyDown}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
        >
          <div className="lightbox-content" onClick={(e) => e.stopPropagation()}>
            <button className="lightbox-close" onClick={handleClose} title="Close">
              x
            </button>
            <img src={src} alt={alt} />
            <div className="lightbox-info">
              {alt && alt !== 'Generated image' && (
                <p className="lightbox-prompt">{alt}</p>
              )}
              <div className="lightbox-meta">
                {width && height && (
                  <span className="meta-dimensions">{width}x{height}</span>
                )}
                {style && <span className="meta-style">{style}</span>}
                {purpose && <span className="meta-purpose">{purpose}</span>}
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default ImageThumbnail;
