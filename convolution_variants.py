from PIL import Image
import numpy as np
from matplotlib import pyplot as plt
from scipy import ndimage as ndi



def get_neighborhood(image, i, j, kernel_size, m, n):
    neighborhood = []
    for x in range(-kernel_size//2 + 1, kernel_size//2 + 1):
        for y in range(-kernel_size//2 + 1, kernel_size//2 + 1):
            if (0 <= i + x < m) and (0 <= j + y < n):
                neighborhood.append(image[i + x][j + y])
    return neighborhood

def median_filter(image, kernel_size):
    result = np.zeros_like(image)
    m = image.shape[0]
    n = image.shape[1]
    for i in range(0, m):
        for j in range(0, n):
            neighbors = get_neighborhood(image, i, j, kernel_size, m, n)
            result[i][j] = np.median(neighbors)
    return result


class NumMatrix:

    def __init__(self, matrix: list[list[int]]):
        self.matrix = matrix
        self.m = len(matrix)
        self.n = len(matrix[0])
        rectMatrix = np.zeros((self.m, self.n), dtype=np.int64)
        for i in range(0,self.m):
            for j in range(0,self.n):
                sum = int(matrix[i][j])
                if i-1>=0 and j-1>=0:
                    sum = sum - rectMatrix[i-1][j-1]
                if i-1>=0:
                    sum = sum + rectMatrix[i-1][j]
                if j-1>=0:
                    sum = sum + rectMatrix[i][j-1]
                rectMatrix[i][j] = sum
        self.rectangle = rectMatrix
        

    def sumRegion(self, row1: int, col1: int, row2: int, col2: int) -> int:
                sum = self.rectangle[row2,col2]
                if row1-1>=0 and col1-1>=0:
                    sum = sum + self.rectangle[row1-1,col1-1]
                if row1-1>=0:
                    sum = sum - self.rectangle[row1-1,col2]
                if col1-1>=0:
                    sum = sum - self.rectangle[row2,col1-1]
                return sum
                

def compute_horizontal_gradient(image,kernel):
    return ndi.convolve(image, kernel)
def compute_vertical_gradient(image,kernel):
    return ndi.convolve(image, kernel)
def gradient_convolution(image, hor_kernel, ver_kernel):
    horizontal_gradient = compute_horizontal_gradient(image, hor_kernel)
    plt.imshow(horizontal_gradient, cmap='gray')
    plt.title('Horizontal Gradient')
    plt.show()
    vertical_gradient = compute_vertical_gradient(image, ver_kernel)
    plt.imshow(vertical_gradient, cmap='gray')
    plt.title('Vertical Gradient')
    plt.show()
    return np.sqrt(horizontal_gradient**2 + vertical_gradient**2)





if __name__== "__main__" :
    #Load the image in grayscale(black and white portrait)
    image_matrix = np.array(Image.open('einstein1.jpg').convert('L'))
    result_median = median_filter(image_matrix, kernel_size=3)
    obj = NumMatrix(image_matrix)
    blur_matrix = np.zeros(image_matrix.shape, dtype = np.float64)
    for i in range(image_matrix.shape[0]):
        for j in range(image_matrix.shape[1]):
            row1 = max(0, i-1)
            col1 = max(0, j-1)
            row2 = min(image_matrix.shape[0]-1, i+1)
            col2 = min(image_matrix.shape[1]-1, j+1)
            blur_matrix[i,j] = obj.sumRegion(row1, col1, row2, col2) / ((row2-row1+1)*(col2-col1+1))
    final_blur_matrix = blur_matrix.astype(np.uint8)
    #Display the original image, the median filtered image and the blurred box image
    plt.imshow(image_matrix, cmap='gray')
    plt.title('Original Image')
    plt.show()
    plt.imshow(result_median, cmap='gray')
    plt.title('MedianFiltered Image')
    plt.show()
    plt.imshow(final_blur_matrix, cmap='gray')
    plt.title('Blurred Image using NumMatrix')
    plt.show()
    image = np.array(Image.open('einstein1.jpg').convert('L'))
    hor_kernel = np.array([[-0.125, 0, 0.125], [-0.25, 0, 0.25], [-0.125, 0, 0.125]])
    ver_kernel = np.array([[-0.125, -0.25, -0.125], [0, 0, 0], [0.125, 0.25, 0.125]])
    result = gradient_convolution(image, hor_kernel, ver_kernel)
    plt.imshow(result, cmap='gray')
    plt.title('Gradient Convolution Result')
    plt.show()
    

    